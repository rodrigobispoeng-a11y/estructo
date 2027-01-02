"""IFC.1: a geometria que transforma a malha de um elemento do IFC na seção, no eixo e no contorno do elemento do Estructo.

Tudo sai da malha em metros, em coordenadas do mundo (`leitura_ifc.MalhaIFC`): o corte por um plano dá a seção, e a projeção na
planta dá o contorno. Assim o leitor não depende de como o programa de origem escreveu o sólido (extrusão, B-rep ou facetas).
Sem Qt.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np
from shapely import make_valid
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.ops import polygonize, unary_union

TOL = 1e-3                  # m: o que conta como o mesmo ponto
DEGRAU = 0.005              # m: diferença de medida que separa dois trechos
MAX_ESTACOES = 60           # peça com mais faces que isso ao longo do eixo é cortada só nas pontas e no meio


def _poligonos(g) -> list[Polygon]:
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for x in getattr(g, "geoms", ()) for p in _poligonos(x)]


def corte(vertices, triangulos, eixo: int, valor: float):
    """A área da malha no plano coordenada[eixo] = valor, nas outras duas coordenadas, na ordem. Regra par-ímpar: o furo sai vazio."""
    v = np.asarray(vertices, float)
    d = v[:, eixo] - valor
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)                     # o vértice no plano passa para um lado só
    t = np.asarray(triangulos, int)
    lados = d[t] > 0
    cruza = lados.any(axis=1) & ~lados.all(axis=1)
    outros = [k for k in range(3) if k != eixo]
    segmentos = set()
    for tri in t[cruza]:
        pontos = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = sorted((tri[i], tri[j]))                     # a mesma conta nos dois triângulos do lado
            if (d[a] > 0) != (d[b] > 0):
                q = v[a] + (v[b] - v[a]) * (d[a] / (d[a] - d[b]))
                pontos.append(tuple(np.round(q[outros], 5)))
        if len(pontos) == 2 and pontos[0] != pontos[1]:
            s = tuple(sorted(pontos))
            segmentos.symmetric_difference_update({s})          # a face repetida nos dois sentidos (dois corpos encostados) some
    return _areas(segmentos)


def _areas(segmentos):
    if len(segmentos) < 3:
        return Polygon()
    faces = list(polygonize(unary_union([_linha(s) for s in segmentos])))
    dentro = [f for f in faces if _cruzamentos(f.representative_point(), segmentos) % 2]
    return make_valid(unary_union(dentro)) if dentro else Polygon()


def _linha(s):
    from shapely.geometry import LineString
    return LineString(s)


def _cruzamentos(p: Point, segmentos) -> int:
    n = 0
    for (x0, y0), (x1, y1) in segmentos:
        if (y0 > p.y) != (y1 > p.y) and p.x < x0 + (p.y - y0) * (x1 - x0) / (y1 - y0):
            n += 1
    return n


def limpo(g, folga: float = TOL):
    """Sem lascas e sem vértices alinhados."""
    g = make_valid(g.buffer(folga, join_style="mitre").buffer(-2 * folga, join_style="mitre").buffer(folga, join_style="mitre"))
    return unary_union(_poligonos(g)).simplify(folga) if not g.is_empty else Polygon()


def projecao(vertices, triangulos):
    """A sombra da malha na planta: as faces que olham para cima, juntas."""
    v = np.round(np.asarray(vertices, float), 5)
    t = np.asarray(triangulos, int)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    nz = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    escolhidos = np.flatnonzero(nz > 1e-9)
    if not len(escolhidos):
        escolhidos = np.flatnonzero(np.abs(nz) > 1e-9)          # malha aberta ou com o sentido trocado
    return limpo(unary_union([Polygon([a[k, :2], b[k, :2], c[k, :2]]) for k in escolhidos]))


def plano_de_cima(vertices, triangulos) -> tuple[float, float, float] | None:
    """(a, b, c) de z = a·x + b·y + c na face de cima, pelas faces que olham para cima, com o peso da área; None se não é um plano só."""
    v, t = np.asarray(vertices, float), np.asarray(triangulos, int)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    cima = n[:, 2] > 0.5 * np.linalg.norm(n, axis=1) + 1e-12
    if not cima.any():
        return None
    pontos = v[np.unique(t[cima])]
    meio = pontos.mean(axis=0)
    a, b, _ = np.linalg.lstsq(np.c_[pontos[:, :2] - meio[:2], np.ones(len(pontos))], pontos[:, 2] - meio[2], rcond=None)[0]
    c = meio[2] - a * meio[0] - b * meio[1]
    return (float(a), float(b), float(c)) if np.abs(pontos[:, 0] * a + pontos[:, 1] * b + c - pontos[:, 2]).max() < 0.02 else None


# --- a seção do pilar -------------------------------------------------------------------------------------------------------------
@dataclass
class Secao:
    """A seção em planta: forma do catálogo de pilares do Estructo, o centro da caixa e as medidas."""
    forma: str                                     # de `elementos.FORMAS_PILAR`
    centro: tuple[float, float]
    angulo: float = 0.0
    b: float = 0.0
    h: float = 0.0
    abas: list | None = None
    canto: str = "Canto 1"
    poligono: list | None = None                   # na planta


def _mm(x: float) -> float:
    return round(float(x), 3) + 0.0


def _retangulo_minimo(p: Polygon):
    """(centro, ângulo em (−45°, 45°], medida em x local, medida em y local)."""
    r = list(p.minimum_rotated_rectangle.exterior.coords)[:4]
    a = math.atan2(r[1][1] - r[0][1], r[1][0] - r[0][0])
    b, h = math.dist(r[0], r[1]), math.dist(r[1], r[2])
    voltas = round(a / (math.pi / 2))
    a -= voltas * math.pi / 2
    if a <= -math.pi / 4 + 1e-6:
        a, voltas = a + math.pi / 2, voltas - 1
    if voltas % 2:
        b, h = h, b
    centro = (sum(q[0] for q in r) / 4, sum(q[1] for q in r) / 4)
    return centro, 0.0 if abs(a) < 1e-5 else a, b, h


def secao_do_pilar(area) -> Secao | None:
    """A seção pelo corte horizontal: retângulo, círculo, L, T, U ou, no que sobra, o polígono."""
    partes = _poligonos(limpo(area))
    if not partes:
        return None
    p = Polygon(max(partes, key=lambda q: q.area).exterior)
    centro, angulo, b, h = _retangulo_minimo(p)
    if p.area >= 0.985 * b * h:
        return Secao("Retangular", centro, angulo, _mm(b), _mm(h))
    pontos = list(p.exterior.coords)[:-1]
    c = (p.centroid.x, p.centroid.y)
    raios = [math.dist(c, q) for q in pontos]
    if len(pontos) >= 8 and max(raios) - min(raios) < 0.02 * max(raios):
        return Secao("Circular", c, 0.0, _mm(2 * max(raios)), _mm(2 * max(raios)))
    return _com_abas(p, centro, angulo) or Secao("Poligonal", centro, 0.0, poligono=[(float(x), float(y)) for x, y in pontos],
                                                 b=_mm(p.bounds[2] - p.bounds[0]), h=_mm(p.bounds[3] - p.bounds[1]))


def _com_abas(p: Polygon, centro, angulo) -> Secao | None:
    """O pilar em L, T ou U: as medidas saem do que falta na caixa, e cada posição possível é desenhada e comparada com o corte."""
    from estructo.geometria.solidos import poligono_abas
    n = len(p.exterior.coords) - 1
    formas = {6: ("Em L",), 8: ("Em T", "Em U")}.get(n, ())
    melhor = None
    for quarto in range(4 if n == 8 else 1):
        a = angulo + quarto * math.pi / 2
        cs, sn = math.cos(a), math.sin(a)
        local = Polygon([((x - centro[0]) * cs + (y - centro[1]) * sn, -(x - centro[0]) * sn + (y - centro[1]) * cs)
                         for x, y in p.exterior.coords])
        x0, y0, x1, y1 = local.bounds
        b, h = x1 - x0, y1 - y0
        falta = _poligonos(limpo(Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]).difference(local)))
        vaos = sorted(((q.bounds[2] - q.bounds[0], q.bounds[3] - q.bounds[1], q.bounds) for q in falta), key=lambda q: q[2][0])
        for forma in formas:
            if forma == "Em L" and len(vaos) == 1:
                u, v, _ = vaos[0]
                abas, cantos = [(b, h - v), (h, b - u)], ("Canto 1", "Canto 2", "Canto 3", "Canto 4")
            elif forma == "Em T" and len(vaos) == 2:
                abas, cantos = [(b, h - vaos[0][1]), (h, b - vaos[0][0] - vaos[1][0])], ("Canto 1",)
            elif forma == "Em U" and len(vaos) == 1:
                u, v, c = vaos[0]
                abas, cantos = [(b, h - v), (h, c[0] - x0), (h, x1 - c[2])], ("Canto 1",)
            else:
                continue
            abas = [(_mm(c), _mm(e)) for c, e in abas]
            if min(min(x) for x in abas) <= 0:
                continue
            for canto in cantos:
                desenho, bx, hy = poligono_abas(forma, abas, canto)
                q = Polygon([(u - bx / 2, v - hy / 2) for u, v in desenho])
                erro = q.symmetric_difference(local).area if q.is_valid else math.inf
                if erro < 0.01 * p.area and (melhor is None or erro < melhor[0]):
                    melhor = erro, Secao(forma, centro, a, _mm(b), _mm(h), abas, canto)
    return melhor[1] if melhor else None


# --- a viga -----------------------------------------------------------------------------------------------------------------------
@dataclass
class Trecho:
    """Um pedaço de viga de seção constante: o eixo em planta, a largura, e o topo e o fundo em cada ponta (m)."""
    a: tuple[float, float]
    b: tuple[float, float]
    largura: float
    topo_a: float
    topo_b: float
    altura: float
    secao: object = None                           # o corte (u da direita para a esquerda, z), para reconhecer I, T e L
    altura_b: float | None = None                  # a altura na outra ponta, quando varia (mísula)
    largura_b: float | None = None                 # a largura na outra ponta, quando varia

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b)

    @property
    def direcao(self) -> tuple[float, float]:
        L = self.comprimento
        return ((self.b[0] - self.a[0]) / L, (self.b[1] - self.a[1]) / L)


def trechos_da_viga(vertices, triangulos, direcao=None) -> list[Trecho]:
    """Os pedaços de seção constante da peça, na ordem do eixo. Vazio se ela não é comprida na planta (peça em pé, curva ou só uma ponta)."""
    v, t = np.asarray(vertices, float), np.asarray(triangulos, int)
    if direcao is None:
        from shapely.geometry import MultiPoint
        casco = MultiPoint(np.round(v[:, :2], 5)).convex_hull
        if not isinstance(casco, Polygon):
            return []
        _c, ang, b, h = _retangulo_minimo(casco)
        direcao = (math.cos(ang), math.sin(ang)) if b >= h else (-math.sin(ang), math.cos(ang))
        if direcao[0] < -1e-9 or (abs(direcao[0]) <= 1e-9 and direcao[1] < 0):
            direcao = (-direcao[0], -direcao[1])
    ux, uy = direcao
    local = np.c_[v[:, 0] * ux + v[:, 1] * uy, -v[:, 0] * uy + v[:, 1] * ux, v[:, 2]]
    s = np.unique(np.round(local[:, 0], 4))
    s = [float(x) for k, x in enumerate(s) if k == 0 or x - s[k - 1] > TOL]
    if len(s) < 2:
        return []
    if len(s) > MAX_ESTACOES:
        s = [s[0], s[0] + 0.05 * (s[-1] - s[0]), s[-1] - 0.05 * (s[-1] - s[0]), s[-1]]
    saida: list[Trecho] = []
    cortes = []
    for s0, s1 in itertools.pairwise(s):
        folga = min(0.25 * (s1 - s0), 0.01)
        c0, c1 = corte(local, t, 0, s0 + folga), corte(local, t, 0, s1 - folga)
        if c0.is_empty or c1.is_empty:
            continue
        cortes.append((s0, s1, c0, c1, folga))
    for s0, s1, c0, c1, folga in cortes:
        x0, z0, x1, z1 = c0.bounds
        w0, f0, w1, f1 = c1.bounds
        meio, largura, altura = (x0 + x1) / 2, x1 - x0, z1 - z0
        muda = lambda depois, antes: depois if abs(depois - antes) >= DEGRAU else None
        sobe = (f1 - z1) * folga / (s1 - s0 - 2 * folga)                     # o corte fica um pouco para dentro: o topo vai até a ponta
        altura_b, largura_b = muda(f1 - f0, altura), muda(w1 - w0, largura)
        z1, f1 = z1 - sobe, f1 + sobe
        if saida and abs(saida[-1].largura - largura) < DEGRAU and abs(saida[-1].altura - altura) < DEGRAU \
                and abs(saida[-1].topo_b - z1) < DEGRAU \
                and altura_b is largura_b is saida[-1].altura_b is saida[-1].largura_b is None and abs(saida[-1].secao.area - c0.area) < 0.02 * c0.area \
                and (min(s1 - s0, saida[-1].comprimento) < 0.05 or abs((f1 - z1) / (s1 - s0) - (saida[-1].topo_b - saida[-1].topo_a) / saida[-1].comprimento) < 0.01):
            saida[-1].b, saida[-1].topo_b = (s1, meio), f1
            continue
        saida.append(Trecho((s0, meio), (s1, meio), largura, z1, f1, altura, c0, altura_b, largura_b))
    for x in saida:
        (sa, la), (sb, _lb) = x.a, x.b
        x.a, x.b = (sa * ux - la * uy, sa * uy + la * ux), (sb * ux - la * uy, sb * uy + la * ux)
    return saida


def eixo_curvo(vertices, triangulos) -> tuple[list[tuple[float, float]], float] | None:
    """A viga curva ou quebrada num corpo só: a polilinha do meio, pelos dois lados compridos com o mesmo número de vértices."""
    partes = _poligonos(projecao(vertices, triangulos))
    return eixo_do_contorno(partes[0]) if len(partes) == 1 else None


def eixo_do_contorno(area: Polygon) -> tuple[list[tuple[float, float]], float] | None:
    """(polilinha do meio, largura) da faixa curva ou quebrada, pelo contorno dela."""
    pts = list(area.exterior.coords)[:-1]
    n = len(pts)
    if n < 6 or n % 2:
        return None
    melhor = None
    for k in range(n // 2):
        um = [pts[(k + i) % n] for i in range(n // 2)]
        outro = [pts[(k - 1 - i) % n] for i in range(n // 2)]
        larguras = [math.dist(a, b) for a, b in zip(um, outro)]
        if max(larguras[0], larguras[-1]) - min(larguras[0], larguras[-1]) < 0.02 and (melhor is None or sum(larguras) < melhor[0]):
            melhor = sum(larguras), [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(um, outro)], larguras[0]
    if melhor is None:
        return None
    _soma, eixo, largura = melhor
    comprimento = sum(math.dist(a, b) for a, b in itertools.pairwise(eixo))
    return (eixo, _mm(largura)) if abs(comprimento * largura - area.area) < 0.05 * area.area else None


def volume(vertices, triangulos) -> float:
    v, t = np.asarray(vertices, float), np.asarray(triangulos, int)
    v = v - v.mean(axis=0)
    return abs(float(np.einsum("ij,ij->i", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum()) / 6.0)


def tem_furo(vertices, triangulos, direcao, minimo: float = 0.01) -> bool:
    """Se a viga, vista de lado, tem um furo que a atravessa (m²)."""
    v, (ux, uy) = np.asarray(vertices, float), direcao
    de_lado = np.c_[v[:, 0] * ux + v[:, 1] * uy, v[:, 2], v[:, 0] * uy - v[:, 1] * ux]
    return any(Polygon(r).area > minimo for p in _poligonos(projecao(de_lado, triangulos)) for r in p.interiors)


def espelhada(secao):
    """O corte visto do outro lado, para o trecho que troca de sentido."""
    from shapely.affinity import scale
    return None if secao is None else scale(secao, -1.0, 1.0, origin=(0.0, 0.0))


def cheia(t: Trecho) -> float:
    """Quanto a seção do trecho ocupa do retângulo que a envolve."""
    if t.secao is None or getattr(t.secao, "geom_type", "") not in ("Polygon", "MultiPolygon") or t.secao.is_empty:
        return 1.0
    x0, y0, x1, y1 = t.secao.bounds
    return t.secao.area / max((x1 - x0) * (y1 - y0), 1e-9)


def multi(g) -> MultiPolygon:
    return MultiPolygon(_poligonos(g))
