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
    for c in _consolos(peca):
        triangulos = [(f[0], a, b) for f in FACES_CONSOLO for a, b in zip(f[1:], f[2:])]
        saida.append(([(*p, z) for p, z in consolo_na_peca._vertices(c)], triangulos, ARESTAS_CONSOLO))
    return saida


def _consolos(peca) -> list:
    return consolo_na_peca.do_pilar(peca) if _em_pe(peca) else []


# --- linhas visíveis ---------------------------------------------------------------------------------
def linhas(peca) -> list[tuple]:
    """[((x0, y0), (x1, y1))] em m na folha: as arestas que se veem, com os furos da viga na face da frente."""
    proj = projecao(peca)
    segmentos, triangulos = [], []
    for vertices, tris, arestas in solidos(peca):
        pts = np.asarray(vertices, float) @ proj.matriz.T
        tris = np.asarray(tris, int)
        segmentos += [(pts[a], pts[b]) for a, b in _arestas_do_desenho(np.asarray(vertices, float), pts, tris, arestas)]
        triangulos.append(pts[tris])
    segmentos += [(proj.matriz @ np.array(a), proj.matriz @ np.array(b)) for a, b in _furos(peca)]
    planos = _Encobre(np.concatenate(triangulos))
    return [(tuple(map(float, p[:2])), tuple(map(float, q[:2]))) for a, b in segmentos for p, q in planos.visivel(a, b)]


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
    total = sum(p[0] for p in partes)
    return tuple(sum(p[0] * p[k] for p in partes) / total for k in (1, 2, 3))
