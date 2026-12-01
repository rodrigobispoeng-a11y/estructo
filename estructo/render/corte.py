"""Recorte das malhas do render pela caixa (ou plano) de corte da vista 3D (Eng. Rodrigo, 01/12/2026: «permita
renderizar com caixa de corte»; «a caixa não deve aparecer no render»). Sem Qt e sem VTK.

O Mitsuba não tem plano de recorte: a malha é cortada antes. Cada plano mantém o lado da normal (o mesmo contrato de
`estructo.cena3d.PlanoCorte`). Triângulo atravessado vira um ou dois triângulos do lado mantido (recorte de
Sutherland–Hodgman de um polígono por um semiespaço); a malha fechada ganha a tampa na face cortada: os segmentos da
interseção com o plano são unidos em polígonos (shapely.polygonize, com os furos) e triangulados pela triangulação de
Delaunay restrita às arestas (shapely.constrained_delaunay_triangles). A tampa olha para fora (normal −n).
Coordenadas em m.
"""
from __future__ import annotations

import numpy as np

TOL = 1e-9


def _base(n):
    """Dois vetores unitários u, w do plano de normal n, com u × w = n."""
    n = np.asarray(n, float)
    a = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def _juntar_pontas(s2, tol: float = 1e-6):
    """Pontas a menos de `tol` (m) viram o mesmo ponto (o primeiro do grupo): a mesma ponta calculada por dois
    triângulos vizinhos difere no arredondamento, e o polygonize só fecha um contorno com pontas idênticas."""
    from scipy.spatial import cKDTree
    p = s2.reshape(-1, 2).copy()
    pai = np.arange(len(p))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    for i, j in cKDTree(p).query_pairs(tol):
        a, b = raiz(i), raiz(j)
        if a != b:
            pai[max(a, b)] = min(a, b)
    return p[[raiz(i) for i in range(len(p))]].reshape(s2.shape)


def _tampa(segmentos, ponto, n):
    """Triângulos (K, 3, 3) que fecham a seção: polígonos dos segmentos (no plano), virados para −n."""
    import shapely
    from shapely.geometry import MultiLineString
    from shapely.ops import polygonize, unary_union
    if not segmentos:
        return np.zeros((0, 3, 3))
    o = np.asarray(ponto, float)
    u, w = _base(n)
    s = np.asarray(segmentos, float) - o                     # (S, 2, 3)
    s2 = np.stack([s @ u, s @ w], axis=-1)                   # (S, 2, 2)
    s2 = _juntar_pontas(s2)
    linhas = unary_union(MultiLineString([tuple(map(tuple, seg)) for seg in s2 if np.ptp(seg, axis=0).max() > TOL]))
    faces = [pol for pol in polygonize(linhas) if pol.area > TOL]
    # o polygonize devolve as faces do arranjo: a seção com vazio (pilar-parede em U, núcleo) dá a face de fora (com o
    # furo) e também a face do furo. Regra par–ímpar: uma face é material se o seu ponto interior está dentro de um
    # número ímpar de contornos externos (o dela incluído)
    cascas = [shapely.Polygon(pol.exterior) for pol in faces]
    tris = []
    for pol in faces:
        q = pol.representative_point()
        if sum(1 for c in cascas if c.contains(q)) % 2 == 0:
            continue
        for t in shapely.get_parts(shapely.constrained_delaunay_triangles(pol)):
            c = np.asarray(t.exterior.coords)[:3]
            if abs(shapely.area(t)) <= TOL:
                continue
            area = (c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) - (c[2, 0] - c[0, 0]) * (c[1, 1] - c[0, 1])
            if area > 0:                                     # anti-horário em (u, w) = normal +n: inverte para −n
                c = c[[0, 2, 1]]
            tris.append(o + c[:, :1] * u + c[:, 1:2] * w)
    return np.asarray(tris, float).reshape(-1, 3, 3)


def recortar_plano(tri, ponto, normal, tampar: bool = True, marcas=None):
    """Triângulos (M, 3, 3) recortados pelo semiespaço n·(x − ponto) ≥ 0, com a tampa se `tampar`. Com `marcas`
    (M,) booleanas (verdadeiro = triângulo de tampa), devolve (triângulos, marcas) com as da saída."""
    tri = np.asarray(tri, float).reshape(-1, 3, 3)
    mc = np.zeros(len(tri), bool) if marcas is None else np.asarray(marcas, bool)
    n = np.asarray(normal, float)
    n = n / np.linalg.norm(n)
    o = np.asarray(ponto, float)
    d = (tri - o) @ n                                        # (M, 3)
    dentro = d >= -TOL
    todos = dentro.all(axis=1)
    nenhum = (~dentro).all(axis=1)
    saida = [tri[todos]]
    saida_m = [mc[todos]]
    segmentos = []
    for k in np.nonzero(~todos & ~nenhum)[0]:
        p, dd = tri[k], d[k]
        poli, cruz = [], []
        for i in range(3):
            a, b = p[i], p[(i + 1) % 3]
            da, db = dd[i], dd[(i + 1) % 3]
            if da >= -TOL:
                poli.append(a)
            if (da >= -TOL) != (db >= -TOL):
                x = a + (b - a) * (da / (da - db))
                poli.append(x)
                cruz.append(x)
        for j in range(1, len(poli) - 1):
            saida.append(np.array([[poli[0], poli[j], poli[j + 1]]]))
            saida_m.append(mc[k:k + 1])
        if len(cruz) == 2:
            segmentos.append(cruz)
    out = np.concatenate(saida, axis=0)
    om = np.concatenate(saida_m)
    if tampar and segmentos:
        tampa = _tampa(segmentos, o, n)
        out = np.concatenate([out, tampa], axis=0)
        om = np.concatenate([om, np.ones(len(tampa), bool)])
    return out if marcas is None else (out, om)


def recortar(vertices, triangulos, planos, tampar: bool = True, com_tampa: bool = False):
    """A malha (vértices, triângulos) recortada por todos os planos (cada um com .ponto e .normal), com as tampas.
    Devolve (vértices, triângulos) com os vértices repetidos por triângulo; malha vazia se nada sobra. Com
    `com_tampa`, devolve também a máscara dos triângulos que são face cortada (para a cor do corte)."""
    v = np.asarray(vertices, float).reshape(-1, 3)
    t = np.asarray(triangulos, np.int64).reshape(-1, 3)
    tri = v[t]
    mc = np.zeros(len(tri), bool)
    for pl in planos:
        if len(tri) == 0:
            break
        tri, mc = recortar_plano(tri, pl.ponto, pl.normal, tampar, marcas=mc)
    vv, tt = tri.reshape(-1, 3), np.arange(len(tri) * 3, dtype=np.int64).reshape(-1, 3)
    return (vv, tt, mc) if com_tampa else (vv, tt)


def fora_da_caixa(vertices, planos) -> bool:
    """Verdadeiro se todos os vértices estão do lado descartado de algum plano (a peça some inteira)."""
    v = np.asarray(vertices, float).reshape(-1, 3)
    return any(((v - np.asarray(pl.ponto, float)) @ np.asarray(pl.normal, float) < -TOL).all() for pl in planos)


def dentro_da_caixa(vertices, planos) -> bool:
    """Verdadeiro se todos os vértices estão do lado mantido de todos os planos (a peça fica inteira)."""
    v = np.asarray(vertices, float).reshape(-1, 3)
    return all(((v - np.asarray(pl.ponto, float)) @ np.asarray(pl.normal, float) >= -TOL).all() for pl in planos)
