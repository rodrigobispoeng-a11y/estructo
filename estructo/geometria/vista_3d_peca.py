"""Vista 3D da peça pré-moldada na fôrma (PRE.16f, D-2824): projeção paralela sem as linhas encobertas e centro de gravidade.
Sem Qt.

A viga fica deitada, vista de frente (a face da elevação), da ponta inicial e de cima. O pilar fica em pé, visto da frente (a
vista 1), da direita (a vista 2) e de cima. A peça sai reta, no comprimento desenvolvido.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from estructo.geometria import consolo_na_peca
from estructo.geometria.secoes_pecas import CALHA
from estructo.geometria.solidos_pecas import _larguras, _malha, _na_grade

AZIMUTE = math.radians(30.0)
ELEVACAO = math.radians(25.0)
SUAVE = math.cos(math.radians(25.0))    # faces quase alinhadas (seção curva): a aresta só sai no contorno aparente
NA_FRENTE = 1e-4                        # m, o quanto a face precisa estar na frente para encobrir
PEDACO = 2e-3                           # m, pedaço de aresta que não se vê
LADOS_DO_FURO = 24
# as faces do consolo, na numeração de `consolo_na_peca._vertices`
FACES_CONSOLO = ((0, 1, 2, 3), (1, 5, 6, 2), (0, 4, 8, 5, 1), (2, 6, 9, 7, 3), (5, 8, 9, 6), (4, 7, 9, 8), (0, 3, 7, 4))
ARESTAS_CONSOLO = ((0, 1), (1, 2), (2, 3), (3, 0), (1, 5), (2, 6), (5, 6), (5, 8), (6, 9), (8, 9), (8, 4), (9, 7), (4, 0),
                   (7, 3))


@dataclass(frozen=True)
class Projecao:
    """A projeção paralela de (x, y, z), com z para cima; `azimute` positivo mostra também a face de x menor."""
    azimute: float
    elevacao: float = ELEVACAO

    @property
    def matriz(self) -> np.ndarray:
        """Linhas: para a direita e para cima na folha, e a profundidade (cresce para longe de quem olha)."""
        c, s, ce, se = math.cos(self.azimute), math.sin(self.azimute), math.cos(self.elevacao), math.sin(self.elevacao)
        return np.array([[c, -s, 0.0], [s * se, c * se, ce], [s * ce, c * ce, -se]])

    def __call__(self, p) -> tuple[float, float]:
        x, y, _z = self.matriz @ np.asarray(p, float)
        return float(x), float(y)


class _Reto:
    """O eixo reto da peça, no lugar de `solidos_pecas._Eixo`: a viga em (s, u, v) e o pilar em (u, v, s)."""

    def __init__(self, em_pe: bool) -> None:
        self.em_pe = em_pe

    def vertices(self, _s0: float, _s1: float) -> list:
        return []

    def dobra(self, _s: float) -> bool:
        return False

    def ponto(self, s: float, u: float, v: float) -> tuple[float, float, float]:
        return (u, v, s) if self.em_pe else (s, u, v)


def projecao(peca) -> Projecao:
    return Projecao(-AZIMUTE if _em_pe(peca) else AZIMUTE)


def ponto(peca, s: float, u: float, v: float) -> tuple[float, float, float]:
    """O ponto da seção (u, v) na posição `s`, nas coordenadas da vista."""
    return _Reto(_em_pe(peca)).ponto(s, u, v)


def _em_pe(peca) -> bool:
    from estructo.modelo.pecas_pre_moldadas import PILAR
    return peca.elemento == PILAR


def solidos(peca) -> list[tuple]:
    """[(vértices, triângulos, arestas)] da peça e de cada consolo dela."""
    eixo = _Reto(_em_pe(peca))
    saida = [_malha(eixo, [(t.s0, t.s1, _na_grade(t.poligono)) for t in peca.trechos])]
    triangulos = [(f[0], a, b) for f in FACES_CONSOLO for a, b in zip(f[1:], f[2:])]
    return saida + [(vertices, triangulos, ARESTAS_CONSOLO) for vertices in _vertices_dos_consolos(peca)]


def _consolos(peca) -> list:
    return consolo_na_peca.do_pilar(peca) if _em_pe(peca) else []


def _na_lateral(peca) -> list[tuple]:
    """Os consolos na lateral da viga: (s do eixo, u da face, lado, topo, b, comprimento, altura na ponta, mísula)."""
    if _em_pe(peca):
        return []
    saida = []
    for s, lado, rebaixo, b, c, h_ponta, h_misula in peca.consolos:
        trecho = next((t for t in peca.trechos if t.s0 - NA_FRENTE <= s <= t.s1 + NA_FRENTE), peca.trechos[-1])
        saida.append((s, trecho.u1 if lado > 0.0 else trecho.u0, math.copysign(1.0, lado), trecho.v1 - rebaixo, b, c, h_ponta,
                      h_misula))
    return saida


def _vertices_dos_consolos(peca) -> list[list]:
    """Os dez vértices de cada consolo, na ordem de `consolo_na_peca._vertices`."""
    saida = [[(*p, z) for p, z in consolo_na_peca._vertices(c)] for c in _consolos(peca)]
    for s, face, lado, topo, b, c, h_ponta, h_misula in _na_lateral(peca):
        planta = [(s + i * b / 2, face + lado * d) for i, d in ((-1, 0.0), (-1, c), (1, c), (1, 0.0))]
        baixo = topo - h_ponta - h_misula
        saida.append([(*p, topo) for p in planta] + [(*p, z) for p, z in zip(planta, (baixo, topo - h_ponta, topo - h_ponta, baixo))]
                     + [(*planta[0], baixo), (*planta[3], baixo)])
    return saida


# --- linhas visíveis ---------------------------------------------------------------------------------
class Vista:
    """A peça projetada, para tirar das linhas o que o concreto encobre."""

    def __init__(self, peca) -> None:
        self.peca, self.projecao = peca, projecao(peca)
        self.segmentos, triangulos = [], []
        for vertices, tris, arestas in solidos(peca):
            vertices, tris = np.asarray(vertices, float), np.asarray(tris, int)
            pts = vertices @ self.projecao.matriz.T
            self.segmentos += [(vertices[a], vertices[b]) for a, b in _arestas_do_desenho(vertices, pts, tris, arestas)]
            triangulos.append(pts[tris])
        self.encobre = _Encobre(np.concatenate(triangulos))

    def linhas(self) -> list[tuple]:
        """[((x0, y0), (x1, y1))] em m na folha: as arestas que se veem, com os furos da viga na face da frente."""
        no_plano, encontros = [], []
        consolos = _consolos(self.peca)
        for c in consolos:
            no_plano += _no_mesmo_plano(c, [x for x in consolos if x is not c], self.peca.comprimento)
            encontros += _encontro_com_o_pilar(c, self.peca.comprimento)
        for x, face, lado, topo, b, *_medidas in _na_lateral(self.peca):
            if any(_topo_continua(t, face, lado, topo) for t in self.peca.trechos if t.s0 - NA_FRENTE <= x <= t.s1 + NA_FRENTE):
                no_plano.append(((x - b / 2, face, topo), (x + b / 2, face, topo)))
        segmentos = self.segmentos
        for tirar in no_plano:
            segmentos = [resto for x in segmentos for resto in _sem_o_trecho(*x, *tirar)]
        return self.visiveis([*segmentos, *encontros, *_furos(self.peca)])

    def pinos(self) -> list[tuple]:
        """As partes visíveis dos pinos dos consolos (D-2972): as duas geratrizes de fora e o círculo de cima."""
        c, s = math.cos(self.projecao.azimute), math.sin(self.projecao.azimute)
        segmentos = []
        for x in _consolos(self.peca):
            if x.pino is None:
                continue
            (u, v), r, alto = x.pino.centro, x.pino.diametro / 2, x.topo + x.pino.altura
            for lado in (-r, r):
                p = (u + c * lado, v - s * lado)           # para a direita na folha
                segmentos.append(((*p, x.topo), (*p, alto)))
            volta = [(u + r * math.cos(a), v + r * math.sin(a), alto) for a in (math.pi * n / 6 for n in range(13))]
            segmentos += zip(volta, volta[1:])
        return self.visiveis(segmentos)

    def visiveis(self, segmentos) -> list[tuple]:
        """As partes de cada segmento (dois pontos da peça, em m) que se veem, na folha."""
        m = self.projecao.matriz
        return [(tuple(map(float, p[:2])), tuple(map(float, q[:2]))) for a, b in segmentos
                for p, q in self.encobre.visivel(m @ np.asarray(a, float), m @ np.asarray(b, float))]


def linhas(peca) -> list[tuple]:
    return Vista(peca).linhas()


def _topo_continua(trecho, face: float, lado: float, topo: float) -> bool:
    """O topo do consolo da viga fica no plano de uma face de cima da seção, que acaba nele."""
    from shapely.geometry import Point, Polygon
    pts = [*trecho.poligono, trecho.poligono[0]]
    return Polygon(pts).contains(Point(face - lado * PEDACO, topo - PEDACO)) and any(
        max(abs(p[1] - topo), abs(q[1] - topo)) <= NA_FRENTE and min(abs(p[0] - face), abs(q[0] - face)) <= NA_FRENTE
        for p, q in zip(pts, pts[1:]))


def _no_mesmo_plano(c, outros, fim: float) -> list[tuple]:
    """Os trechos de aresta entre a face do pilar e a do consolo que a continua no mesmo plano: ali não há linha, como nas
    vistas da fôrma (D-2822). De lado, a quina do pilar, menos na altura em que outro consolo encosta nela; em cima, o consolo
    que nasce no topo do pilar."""
    from shapely.geometry import LineString, Point, Polygon
    fora = np.array([math.cos(c.direcao), math.sin(c.direcao)])
    secao = [np.asarray(p, float) for p in c.secao]
    saida = []
    for p in c.face:
        for k, q in enumerate(secao):
            if math.dist(p, q) > NA_FRENTE:
                continue
            for r in (secao[k - 1], secao[(k + 1) % len(secao)]):
                lado = (r - q) / max(math.dist(r, q), 1e-12)
                if lado @ fora < -1.0 + 1e-6:              # o lado do pilar vem na direção do consolo
                    alturas = [(c.base, c.topo)]
                    for x in outros:
                        if LineString(x.face).distance(Point(p)) <= NA_FRENTE:
                            alturas = [(a, b) for z0, z1 in alturas for a, b in ((z0, min(z1, x.base)), (max(z0, x.topo), z1))
                                       if b - a > NA_FRENTE]
                    saida += [((*p, z0), (*p, z1)) for z0, z1 in alturas]
    if abs(c.topo - fim) <= NA_FRENTE:
        saida += [((*p, c.topo), (*q, c.topo)) for linha in _face_no_consolo(c) for p, q in zip(linha, linha[1:])]
        raiz = LineString([c.planta[1], c.planta[0], c.planta[3], c.planta[2]]).intersection(Polygon(c.secao))
        for parte in getattr(raiz, "geoms", [raiz]):       # o que entra no pilar, no mesmo plano do topo dele
            pts = list(parte.coords) if parte.length > 0.0 else []
            saida += [((*p, c.topo), (*q, c.topo)) for p, q in zip(pts, pts[1:])]
    return saida


def _face_no_consolo(c) -> list[list]:
    """As partes do contorno do pilar em que o consolo encosta ou entra, em planta."""
    from shapely.geometry import LineString, Polygon
    contorno = LineString([*c.secao, c.secao[0]]).intersection(Polygon(c.planta).buffer(NA_FRENTE, join_style="mitre"))
    if contorno.geom_type == "MultiLineString":
        from shapely.ops import linemerge
        contorno = linemerge(contorno)
    return [list(x.coords) for x in getattr(contorno, "geoms", [contorno]) if x.length > PEDACO]


def _sem_o_trecho(a, b, p, q) -> list[tuple]:
    """O segmento a-b sem a parte que coincide com p-q, da mesma reta."""
    a, b, p, q = (np.asarray(x, float) for x in (a, b, p, q))
    comprimento = float(np.linalg.norm(b - a))
    if comprimento < NA_FRENTE:
        return [(a, b)]
    d = (b - a) / comprimento
    t0, t1 = sorted(((p - a) @ d, (q - a) @ d))
    if any(np.linalg.norm(x - a - ((x - a) @ d) * d) > NA_FRENTE for x in (p, q)):
        return [(a, b)]
    if min(t1, comprimento) - max(t0, 0.0) <= NA_FRENTE:
        return [(a, b)]
    return [(a + d * x, a + d * y) for x, y in ((0.0, t0), (t1, comprimento)) if y - x > NA_FRENTE]


def _encontro_com_o_pilar(c, fim: float) -> list[tuple]:
    """A linha em que o topo, o fundo e os lados do consolo entram na face que não é plana ou é oblíqua a ele."""
    if math.dist(c.planta[0], c.face[0]) <= NA_FRENTE and math.dist(c.planta[3], c.face[1]) <= NA_FRENTE:
        return []
    fora = (math.cos(c.direcao), math.sin(c.direcao))
    meio = tuple((a + b) / 2 for a, b in zip(*c.face))

    def fundo(p):                                          # a mísula sobe da face até a ponta
        frente = (p[0] - meio[0]) * fora[0] + (p[1] - meio[1]) * fora[1]
        return (*p, c.base + c.h_misula * min(max(frente / c.comprimento, 0.0), 1.0))
    saida = []
    for linha in _face_no_consolo(c):
        for p, q in zip(linha, linha[1:]):
            saida.append((fundo(p), fundo(q)))
            if abs(c.topo - fim) > NA_FRENTE:              # no topo do pilar os dois ficam no mesmo plano
                saida.append(((*p, c.topo), (*q, c.topo)))
        for p in (linha[0], linha[-1]):
            de_lado = (p[1] - meio[1]) * fora[0] - (p[0] - meio[0]) * fora[1]
            if abs(abs(de_lado) - c.b / 2) <= 2 * NA_FRENTE:       # onde a lateral do consolo entra na face
                saida.append((fundo(p), (*p, c.topo)))
    return saida


def _arestas_do_desenho(vertices, pts, tris, arestas) -> list[tuple[int, int]]:
    """Sem as arestas entre faces quase alinhadas (a seção redonda), menos no contorno aparente."""
    faces = defaultdict(list)
    normais = np.cross(vertices[tris[:, 1]] - vertices[tris[:, 0]], vertices[tris[:, 2]] - vertices[tris[:, 0]])
    normais /= np.maximum(np.linalg.norm(normais, axis=1, keepdims=True), 1e-12)
    a, b, c = (pts[tris[:, k], :2] for k in range(3))
    giro = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    for k, t in enumerate(tris):
        for i in range(3):
            faces[tuple(sorted((int(t[i]), int(t[i - 1]))))].append(k)
    saida = []
    for p, q in arestas:
        ks = faces.get((min(p, q), max(p, q)), ())
        if len(ks) == 2 and normais[ks[0]] @ normais[ks[1]] > SUAVE and giro[ks[0]] * giro[ks[1]] > 0.0:
            continue
        saida.append((p, q))
    return saida


class _Encobre:
    """Tira de um segmento o que os triângulos encobrem. Dentro do triângulo e atrás dele são quatro condições lineares ao
    longo do segmento, então cada triângulo encobre um intervalo só."""

    def __init__(self, triangulos: np.ndarray) -> None:
        a, b, c = triangulos[:, 0], triangulos[:, 1], triangulos[:, 2]
        n = np.cross(b - a, c - a)
        de_lado = np.abs(n[:, 2]) < 1e-9
        a, b, c, n = (x[~de_lado] for x in (a, b, c, n))
        volta = (n[:, 2] < 0.0)[:, None]
        b, c, n = np.where(volta, c, b), np.where(volta, b, c), np.where(volta, -n, n)
        self.a, self.n = a, n
        self.lados = []
        for p, q in ((a, b), (b, c), (c, a)):
            d = q[:, :2] - p[:, :2]
            d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12)
            self.lados.append((p[:, :2], np.stack([-d[:, 1], d[:, 0]], axis=1)))

    def _condicoes(self, p):
        """Cada uma ≥ 0 onde o ponto está encoberto."""
        saida = [np.einsum("ij,ij->i", p[:2] - o, m) + 1e-9 for o, m in self.lados]
        na_face = self.a[:, 2] - ((p[:2] - self.a[:, :2]) * self.n[:, :2]).sum(axis=1) / self.n[:, 2]
        saida.append(p[2] - na_face - NA_FRENTE)
        return np.array(saida)

    def visivel(self, p, q) -> list[tuple]:
        f0, f1 = self._condicoes(p), self._condicoes(q)
        t0, t1 = np.zeros(f0.shape[1]), np.ones(f0.shape[1])
        with np.errstate(divide="ignore", invalid="ignore"):
            corte = f0 / (f0 - f1)
        for x0, x1, x in zip(f0, f1, corte):
            t0 = np.where((x0 < 0.0) & (x1 >= 0.0), np.maximum(t0, x), t0)
            t1 = np.where((x0 >= 0.0) & (x1 < 0.0), np.minimum(t1, x), t1)
            t1 = np.where((x0 < 0.0) & (x1 < 0.0), -1.0, t1)
        encobertos = sorted((a, b) for a, b in zip(t0, t1) if b > a)
        comprimento = float(np.linalg.norm(q[:2] - p[:2]))
        saida, onde = [], 0.0
        for a, b in [*encobertos, (1.0, 1.0)]:
            if (a - onde) * comprimento > PEDACO:
                saida.append((p + (q - p) * onde, p + (q - p) * a))
            onde = max(onde, b)
        return saida


def _furos(peca) -> list[tuple]:
    """O contorno de cada furo da viga na face da frente."""
    saida = []
    for s, largura, alto, topo, circular in peca.furos:
        trecho = next((t for t in peca.trechos if t.s0 - 1e-6 <= s <= t.s1 + 1e-6), None)
        if trecho is None:
            continue
        meio = trecho.v1 - topo - alto / 2
        faixa = next((x for x in _larguras(_na_grade(trecho.poligono)) if x[2] - 1e-6 <= meio <= x[3] + 1e-6), None)
        if faixa is None:
            continue
        if circular:
            giros = [2.0 * math.pi * k / LADOS_DO_FURO for k in range(LADOS_DO_FURO)]
            pts = [(s + largura / 2 * math.cos(g), meio + largura / 2 * math.sin(g)) for g in giros]
        else:
            pts = [(s + i * largura / 2, meio + j * alto / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        pts = [(x, faixa[0], v) for x, v in pts]
        saida += list(zip(pts, [*pts[1:], pts[0]]))
    return saida


# --- centro de gravidade -----------------------------------------------------------------------------
ALCA_NA_BORDA = 0.05                                # m, da alça à borda da face de cima


def lugar_da_alca(peca, trecho) -> float:
    """m, a posição da alça da viga na largura: em cima do centro de gravidade da peça ou, quando ele cai fora da face de cima, o mais perto
    dele que a borda deixa (PRE.11d, D-2970). Na calha, no meio, entre as paredes (D-2824)."""
    no_topo = [u for u, v in trecho.poligono if v > trecho.v1 - 1e-6]
    if trecho.secao == CALHA:
        return (trecho.u0 + trecho.u1) / 2
    de, ate = min(no_topo), max(no_topo)
    borda = min(ALCA_NA_BORDA, (ate - de) / 2)
    return min(max(centro_de_gravidade(peca)[1], de + borda), ate - borda)


def fora_do_centro(peca, alca: float) -> float:
    """m, o afastamento na largura entre as alças, a `alca` das pontas, e o centro de gravidade da peça."""
    centro = centro_de_gravidade(peca)[1]
    return max(abs(lugar_da_alca(peca, next(t for t in peca.trechos if t.s0 - 1e-6 <= s <= t.s1 + 1e-6)) - centro)
               for s in (alca, peca.comprimento - alca))


def centro_de_gravidade(peca) -> tuple[float, float, float]:
    """(s, u, v) m, do concreto maciço: sem descontar os furos, como o volume e o peso da peça."""
    from shapely.geometry import Polygon
    partes = []                                     # (volume, s, u, v)
    for t in peca.trechos:
        c = Polygon(t.poligono).centroid
        partes.append((t.area * (t.s1 - t.s0), (t.s0 + t.s1) / 2, c.x, c.y))
    for c in _consolos(peca):
        (x0, y0), (x1, y1) = c.face
        fora = (math.cos(c.direcao), math.sin(c.direcao))
        for volume, s, d in ((c.b * c.comprimento * c.h_ponta, c.topo - c.h_ponta / 2, c.comprimento / 2),
                             (c.b * c.comprimento * c.h_misula / 2, c.topo - c.h_ponta - c.h_misula / 3, c.comprimento / 3)):
            partes.append((volume, s, (x0 + x1) / 2 + fora[0] * d, (y0 + y1) / 2 + fora[1] * d))
    for s, face, lado, topo, b, c, h_ponta, h_misula in _na_lateral(peca):
        partes.append((b * c * h_ponta, s, face + lado * c / 2, topo - h_ponta / 2))
        partes.append((b * c * h_misula / 2, s, face + lado * c / 3, topo - h_ponta - h_misula / 3))
    total = sum(p[0] for p in partes)
    return tuple(sum(p[0] * p[k] for p in partes) / total for k in (1, 2, 3))
