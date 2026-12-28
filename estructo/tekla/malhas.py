"""Sólido de malha → placa nativa do Tekla (TK.3): um contorno com espessura, cortado por planos. Sem Qt.

Toda malha em que as faces ou são paralelas a uma direção ou estão num plano de apoio (com o sólido inteiro de um lado dele) é exatamente
o contorno dela, visto naquela direção, com espessura, menos o que passa desses planos: cada reta naquela direção entra e sai do sólido
uma vez só, por um dos planos. Serve à sapata chanfrada, ao lance de escada, ao trecho de muro em esquadria e ao consolo.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

TOL = 1e-4                # m
TOL_DIRECAO = 1e-5
FRESTA = 1e-5             # m: entre triângulos vizinhos, pelo arredondamento do recorte
AREA_MINIMA = 1e-4        # m²
MAX_PLANOS = 80


@dataclass(frozen=True)
class Placa:
    """`contorno` no meio da espessura; `planos`: (ponto, normal para fora) do que é cortado. Medidas em m."""
    contorno: tuple
    furos: tuple
    normal: tuple
    espessura: float
    planos: tuple = ()


def _faces(v, t) -> list[tuple[np.ndarray, float]]:
    """Os planos das faces: (normal para fora, distância à origem), sem repetir, do de maior área ao de menor."""
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    area = np.linalg.norm(n, axis=1)
    bons = area > 1e-9
    n, area, t = n[bons] / area[bons][:, None], area[bons], t[bons]
    d = np.einsum("ij,ij->i", n, v[t[:, 0]])
    planos: list[list] = []
    # MT.2d: os planos já achados em colunas, para comparar cada triângulo com todos de uma vez; o parafuso tem dezenas
    ns, ds, soma = np.empty((len(d), 3)), np.empty(len(d)), 0
    for k in np.argsort(-area):
        achados = np.flatnonzero((np.abs(ds[:soma] - d[k]) < TOL) & (ns[:soma] @ n[k] > 1 - 1e-8))
        if len(achados):
            planos[achados[0]][2] += area[k]
        else:
            planos.append([n[k], d[k], area[k]])
            ns[soma], ds[soma], soma = n[k], d[k], soma + 1
    planos.sort(key=lambda q: -q[2])
    return [(q[0], float(q[1])) for q in planos]


def como_placa(vertices, triangulos, deitada: bool = False) -> list[Placa]:
    """As placas que juntas são a malha fechada; vazio quando ela não tem essa forma. Triângulos com a normal para fora. `deitada`: o contorno
    em planta sempre que der, como se lança a sapata; senão, a direção que pede menos cortes."""
    v, t = np.asarray(vertices, float), np.asarray(triangulos, int)
    if len(v) < 4 or len(t) < 4:
        return []
    centro = v.mean(axis=0)
    v = v - centro
    faces = _faces(v, t)
    if not faces:
        return []
    direcoes = [np.array([0.0, 0.0, 1.0])]
    for n, _d in faces[:40]:
        if all(abs(n @ q) < 1 - 1e-8 for q in direcoes):
            direcoes.append(n)
    melhor = None
    for z in direcoes:
        cortes = [(n, d) for n, d in faces if abs(n @ z) > TOL_DIRECAO]
        if len(cortes) > MAX_PLANOS or (melhor and len(cortes) >= len(melhor[1])):
            continue
        if all((v @ n).max() <= d + TOL for n, d in cortes):
            melhor = (z, cortes)
            if len(cortes) == 2 and all(abs(n @ z) > 1 - 1e-8 for n, _d in cortes):
                break                                                  # espessura constante: sem corte nenhum
            if deitada and z is direcoes[0]:
                break
    return _montar(v, t, *melhor, centro) if melhor else []


def _montar(v, t, z, cortes, centro) -> list[Placa]:
    x = np.array([1.0, 0.0, 0.0]) if abs(z[2]) > 1 - 1e-8 else np.cross([0.0, 0.0, 1.0], z)
    x = x / np.linalg.norm(x)
    y = np.cross(z, x)
    plano = np.column_stack([v @ x, v @ y])
    partes = shapely.polygons(plano[t])
    partes = partes[shapely.area(partes) > 1e-9]
    visto = unary_union(shapely.buffer(partes, FRESTA, quad_segs=16, join_style="mitre")).buffer(-FRESTA, join_style="mitre").simplify(TOL)
    casca = MultiPoint(plano).convex_hull.simplify(TOL)
    if abs(casca.area - visto.area) < 1e-4 * casca.area:
        visto = casca                                                  # sem os pontos a mais que a união dos triângulos deixa
    s = v @ z
    baixo, cima = float(s.min()), float(s.max())
    meio = (baixo + cima) / 2

    def ponto(q):
        return tuple(float(c) for c in centro + q[0] * x + q[1] * y + meio * z)
    planos = tuple((tuple(float(c) for c in centro + n * d), tuple(float(c) for c in n)) for n, d in cortes if abs(n @ z) < 1 - 1e-8)
    return [Placa(tuple(ponto(q) for q in g.exterior.coords[:-1]), tuple(tuple(ponto(q) for q in f.coords[:-1]) for f in g.interiors
                                                                          if Polygon(f).area > AREA_MINIMA),
                  tuple(float(c) for c in z), cima - baixo, planos)
            for g in sorted(getattr(visto, "geoms", [visto]), key=lambda g: g.bounds) if g.area > AREA_MINIMA]


def aneis(vertices, triangulos, por_anel: int) -> list[tuple[list, list]]:
    """A malha de uma varredura (muro em mais de um trecho, tubulão), com `por_anel` vértices em cada seção, separada de seção em seção."""
    v = np.asarray(vertices, float)
    n = len(v) // por_anel
    if n < 3 or len(v) != n * por_anel:
        return [(vertices, triangulos)]
    saida = []
    for k in range(n - 1):
        a, b = v[k * por_anel:(k + 1) * por_anel], v[(k + 1) * por_anel:(k + 2) * por_anel]
        w = np.vstack([a, b])
        lados = [f for i in range(por_anel) for j in [(i + 1) % por_anel]
                 for f in ((i, por_anel + i, por_anel + j), (i, por_anel + j, j))]
        tris = lados + _tampa(a, 0) + [q[::-1] for q in _tampa(b, por_anel)]
        if _volume(w, tris) < 0:
            tris = [q[::-1] for q in tris]
        saida.append((w.tolist(), tris))
    return saida


def _tampa(anel, desde: int) -> list[tuple]:
    """Os triângulos da seção plana, no sentido do anel."""
    from estructo.geometria.triangulacao import triangular
    n = sum(np.cross(p, q) for p, q in zip(anel - anel[0], np.roll(anel, -1, axis=0) - anel[0]))
    n = n / np.linalg.norm(n)
    x = anel[1] - anel[0]
    x = x / np.linalg.norm(x)
    y = np.cross(n, x)
    p = [(float((q - anel[0]) @ x), float((q - anel[0]) @ y)) for q in anel]
    pts, tris = triangular(p)
    de = [min(range(len(p)), key=lambda i, q=q: abs(p[i][0] - q[0]) + abs(p[i][1] - q[1])) for q in pts]
    return [tuple(desde + de[i] for i in t) for t in tris]


def _volume(v, t) -> float:
    a, b, c = (np.asarray(v)[[q[k] for q in t]] for k in range(3))
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6)
