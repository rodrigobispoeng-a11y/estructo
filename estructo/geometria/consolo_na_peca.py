"""O consolo na fôrma do pilar pré-moldado (PRE.16d, D-2822): contorno em planta e arestas nas duas vistas em pé. Sem Qt.

A seção do pilar vem num polígono (u, v), como na planta. A vista 1 olha de baixo da planta (v crescente entra na folha) e a
vista 2, da direita (u decrescente entra na folha). O consolo é o prisma do perfil trapezoidal: reto em cima, com a mísula
embaixo. A aresta que o pilar encobre sai tracejada (NBR 8403).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import LineString, MultiPoint, Polygon
from shapely.ops import linemerge, unary_union

from estructo.geometria.arestas_peca import _cortes
from estructo.modelo.consolos import _no_pilar

TOL = 1e-4                       # m
FOLGA = 1e-5                     # m, para tirar uma linha de cima da outra


@dataclass(frozen=True)
class Pino:
    """O pino do aparelho de apoio, em pé no topo do consolo (D-2972)."""
    diametro: float
    altura: float                    # acima do topo do consolo
    centro: tuple                    # no (u, v) da seção


@dataclass(frozen=True)
class ConsoloNaPeca:
    nome: str
    topo: float                      # s do topo, da base da peça
    direcao: float                   # rad, do eixo u da seção
    b: float
    comprimento: float
    h_ponta: float
    h_misula: float
    planta: tuple                    # raiz direita, ponta direita, ponta esquerda, raiz esquerda, no (u, v) da seção
    face: tuple                      # direita e esquerda, onde a mísula começa (a raiz entra mais na face curva)
    trecho: object                   # o trecho do pilar em que ele encosta
    pino: Pino | None = None
    id: str = ""                     # o do consolo no modelo

    @property
    def secao(self) -> tuple:
        return tuple(self.trecho.poligono)

    @property
    def base(self) -> float:
        return self.topo - self.h_ponta - self.h_misula

    def na_vista(self, eixo: str) -> tuple[float, float]:
        """De onde a onde o consolo vai na largura da vista."""
        k = 0 if eixo == "u" else 1
        return min(p[k] for p in self.planta), max(p[k] for p in self.planta)


def do_pilar(peca) -> list[ConsoloNaPeca]:
    """Os consolos da peça, de cima para baixo."""
    saida = []
    for k, (topo, direcao, afastamento, b, c, h_ponta, h_misula) in enumerate(peca.consolos):
        meio = topo - (h_ponta + h_misula) / 2
        trecho = next((x for x in peca.trechos if x.s0 - TOL <= meio <= x.s1 + TOL), peca.trechos[-1])
        onde = _no_pilar(tuple(trecho.poligono), direcao, afastamento, b)
        if onde is None:
            continue
        m = b / 2
        planta = tuple(onde.ponto(s, t) for s, t in ((-onde.recuo, -m), (c, -m), (c, m), (-onde.recuo, m)))
        nome = peca.nomes_consolos[k] if k < len(peca.nomes_consolos) else ""
        pino = peca.pinos[k] if k < len(peca.pinos) else None
        saida.append(ConsoloNaPeca(nome, topo, direcao, b, c, h_ponta, h_misula, planta,
                                   (onde.ponto(0.0, -m), onde.ponto(0.0, m)), trecho,
                                   Pino(pino[0], pino[2], onde.ponto(pino[1])) if pino else None,
                                   peca.ids_consolos[k] if k < len(peca.ids_consolos) else ""))
    return sorted(saida, key=lambda x: (-x.topo, x.direcao))


def em_planta(consolo: ConsoloNaPeca) -> list[tuple[float, float]]:
    """O contorno do consolo fora da seção do pilar."""
    fora = Polygon(consolo.planta).difference(Polygon(consolo.secao))
    partes = [g for g in getattr(fora, "geoms", [fora]) if g.area > TOL * TOL]
    maior = max(partes, key=lambda g: g.area, default=Polygon(consolo.planta))
    return list(maior.exterior.coords)[:-1]


def _olhar(p, eixo: str) -> tuple[float, float]:
    """(posição na vista, profundidade a partir de quem olha)."""
    return (p[0], p[1]) if eixo == "u" else (p[1], -p[0])


def _vertices(c: ConsoloNaPeca) -> list[tuple]:
    """[(ponto em planta, s)]: 0 a 3, em cima, na ordem da planta; 4 a 7, embaixo; 8 e 9, embaixo, na face."""
    d, e = c.base, c.topo - c.h_ponta
    return [(p, c.topo) for p in c.planta] + list(zip(c.planta, (d, e, e, d))) + [(p, d) for p in c.face]


# faces do prisma: as arestas de cada uma
_ARESTAS = {"direita": ((0, 1), (1, 5), (5, 8), (8, 4), (4, 0)), "ponta": ((1, 2), (2, 6), (6, 5), (5, 1)),
            "esquerda": ((2, 3), (2, 6), (6, 9), (9, 7), (7, 3)), "baixo": ((8, 5), (5, 6), (6, 9), (9, 8)),
            "raiz": ((4, 0), (7, 3))}


def silhueta(c: ConsoloNaPeca, eixo: str) -> Polygon:
    """A projeção do consolo na vista, em (posição, s)."""
    return MultiPoint([(_olhar(p, eixo)[0], z) for p, z in _vertices(c)]).convex_hull


def _da_frente(c: ConsoloNaPeca, eixo: str) -> set[str]:
    """As faces voltadas para quem olha."""
    ux, uy = math.cos(c.direcao), math.sin(c.direcao)
    normais = {"direita": (uy, -ux), "ponta": (ux, uy), "esquerda": (-uy, ux), "raiz": (-ux, -uy)}
    if c.h_misula > TOL:
        normais["baixo"] = (ux, uy)
    return {nome for nome, n in normais.items() if _olhar(n, eixo)[1] < -1e-6}


def na_frente(c: ConsoloNaPeca, eixo: str) -> bool:
    """Se o consolo sai para o lado de quem olha."""
    return "ponta" in _da_frente(c, eixo)


def na_largura(p, eixo: str) -> float:
    """A posição do ponto da planta na largura da vista."""
    return _olhar(p, eixo)[0]


def pino_na_vista(c: ConsoloNaPeca, trechos, eixo: str) -> list[tuple[float, float, bool]]:
    """[(de s, até s, à vista)] do pino, de baixo para cima: o pilar o encobre só na altura em que passa na frente dele."""
    h, fundo = _olhar(c.pino.centro, eixo)
    s0, s1 = c.topo, c.topo + c.pino.altura
    cortes = [s0, *sorted({s for t in trechos for s in (t.s0, t.s1) if s0 + TOL < s < s1 - TOL}), s1]
    saida: list[tuple[float, float, bool]] = []
    for a, b in zip(cortes, cortes[1:]):
        trecho = next((t for t in trechos if t.s0 - TOL <= (a + b) / 2 <= t.s1 + TOL), None)
        corte = _cortes([_olhar(p, eixo) for p in trecho.poligono], h) if trecho else ()
        a_vista = not corte or fundo < corte[0] + TOL
        if saida and saida[-1][2] == a_vista:
            saida[-1] = (saida[-1][0], b, a_vista)
        else:
            saida.append((a, b, a_vista))
    return saida


def arestas(c: ConsoloNaPeca, eixo: str) -> tuple:
    """(visíveis, encobertas) do consolo na vista, em linhas (posição, s) do shapely."""
    vertices, frente = _vertices(c), _da_frente(c, eixo)
    olhada = [_olhar(p, eixo) for p in c.secao]
    quinas = sorted({round(p[0], 6) for p in olhada})
    concreto = Polygon(c.secao)
    dentro, encostado = concreto.buffer(-TOL), concreto.buffer(TOL)
    visiveis, encobertas = [], []
    for nome, pares in _ARESTAS.items():
        for i, j in pares:
            (p, zp), (q, zq) = vertices[i], vertices[j]
            na_raiz = {i, j} in ({0, 4}, {3, 7})           # só há aresta aí no que passa da face do pilar
            for a, b in _fora(p, q, encostado if na_raiz else dentro):
                pa, pb = _olhar(_entre(p, q, a), eixo), _olhar(_entre(p, q, b), eixo)
                ks = [0.0, *sorted((x - pa[0]) / (pb[0] - pa[0]) for x in quinas
                                   if min(pa[0], pb[0]) + TOL < x < max(pa[0], pb[0]) - TOL), 1.0]
                for k0, k1 in zip(ks, ks[1:]):
                    km = (k0 + k1) / 2
                    h, fundo = pa[0] + (pb[0] - pa[0]) * km, pa[1] + (pb[1] - pa[1]) * km
                    corte = _cortes(olhada, h)
                    atras = bool(corte) and fundo > corte[0] + TOL
                    linha = LineString([(pa[0] + (pb[0] - pa[0]) * k, zp + (zq - zp) * (a + (b - a) * k)) for k in (k0, k1)])
                    if linha.length > TOL:
                        (visiveis if nome in frente and not atras else encobertas).append(linha)
    return unary_union(visiveis), unary_union(encobertas)


def _entre(p, q, k: float) -> tuple[float, float]:
    return p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k


def _fora(p, q, dentro) -> list[tuple[float, float]]:
    """Os pedaços (0 a 1) da aresta em planta que não estão dentro do concreto do pilar."""
    if math.dist(p, q) < TOL:
        return [] if dentro.covers(MultiPoint([p])) else [(0.0, 1.0)]
    linha = LineString([p, q])
    resto = linha.difference(dentro)
    return [(linha.project(MultiPoint([g.coords[0]]).geoms[0], normalized=True),
             linha.project(MultiPoint([g.coords[-1]]).geoms[0], normalized=True))
            for g in getattr(resto, "geoms", [resto]) if g.length > TOL]


def _linhas(geometria) -> list[list[tuple[float, float]]]:
    """As polilinhas da geometria, sem os vértices alinhados."""
    partes = [g for g in getattr(geometria, "geoms", [geometria]) if g.geom_type == "LineString" and g.length > 2 * TOL]
    if not partes:
        return []
    junto = linemerge(partes) if len(partes) > 1 else partes[0]
    return [list(g.simplify(FOLGA).coords) for g in getattr(junto, "geoms", [junto])]


def vista(consolos, contorno, eixo: str) -> tuple[list, list, list]:
    """A vista do pilar com os consolos, em (posição, s): (contornos fechados, linhas cheias, linhas tracejadas). `contorno`:
    a silhueta do pilar sem eles."""
    pilar = Polygon(contorno)
    formas = [silhueta(c, eixo) for c in consolos]
    # a folga fecha a fresta de arredondamento entre a raiz e a face
    tudo = unary_union([g.buffer(FOLGA, join_style="mitre") for g in (pilar, *formas)]).buffer(-FOLGA, join_style="mitre")
    borda = tudo.boundary.buffer(3 * FOLGA)
    cheias, tracejadas = [], []
    for c, forma in zip(consolos, formas):
        a, b = arestas(c, eixo)
        cheias.append(a)
        tracejadas.append(b)
        # a quina do pilar por trás da qual o consolo de lado encosta: some quando os dois ficam no mesmo plano
        quina = pilar.exterior.intersection(forma.buffer(FOLGA)).difference(borda)
        for g in getattr(quina, "geoms", [quina]):
            if g.geom_type != "LineString" or g.length < TOL or abs(g.coords[0][0] - g.coords[-1][0]) > TOL:
                continue
            degrau = _degrau(c, eixo, g.coords[0][0])
            if degrau > TOL:
                cheias.append(g)
            elif degrau < -TOL:
                tracejadas.append(g)
    cheia = unary_union(cheias).difference(borda)
    tracejada = unary_union(tracejadas).difference(borda).difference(cheia.buffer(FOLGA))
    contornos = [list(g.simplify(FOLGA).exterior.coords)[:-1] for g in getattr(tudo, "geoms", [tudo])]
    return contornos, _linhas(cheia), _linhas(tracejada)


def _degrau(c: ConsoloNaPeca, eixo: str, h: float) -> float:
    """Quanto a frente do consolo fica atrás da frente do pilar na posição `h`, o limite da vista do pilar."""
    secao, planta = ([_olhar(p, eixo) for p in poligono] for poligono in (c.secao, c.planta))
    para_fora = math.copysign(10 * TOL, sum(x for x, _d in planta) / len(planta) - h)
    pilar, dele = _cortes(secao, h - para_fora), _cortes(planta, h + para_fora)
    return dele[0] - pilar[0] if pilar and dele else 0.0
