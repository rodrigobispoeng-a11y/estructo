"""O que as pranchas de montagem têm em comum: vistas da cena em linhas, parafusos e chumbadores, concreto, chamadas, cotas e títulos (MET.22d).

As vistas chegam em mm nos eixos do edifício (ou do nó); a folha os leva para o papel por `f.em` e `f.p`. Sem Qt.
"""
from __future__ import annotations

import math
from itertools import pairwise

import numpy as np
from shapely import contains_xy
from shapely.geometry import Polygon

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    N_CHAPA,
    N_CHUMBADOR,
    N_CONCRETO,
    N_CORTE,
    N_EIXO,
    N_FURO,
    N_MARCA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    _Folha,
    _largura,
    _mm,
    _tracejar,
)
from estructo.aplicacoes.sapata_desenho import N_COTA, N_TITULO
from estructo.desenho import documento as dd
from estructo.desenho.cotas_metalica import COTA, MARCA, comeco_da_chamada
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.geometria import vista_de_solidos as vs
from estructo.geometria.guardados import Guardados
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo.elementos import DesenhoPlanta

QUADRO_MM = 0.06                 # do mapa de profundidades, no papel
PARALELAS = math.cos(0.03)
JUNTO_MM = 0.35                  # linhas paralelas mais perto do que isto, no papel, viram uma
TRACO_LONGO = (3.6, 1.6)
TRACO_CURTO = (2.0, 1.0)
EIXO_LONGO = (9.0, 3.0)
CONCORDANCIA = "concordância"    # a linha em que a curva do perfil encontra a parte reta: cheia, na pena fina das encobertas
NIVEL_DO_TIPO = {mc.PARAFUSO: N_FURO, CONCORDANCIA: N_OCULTA, pd.PERFIL: N_PERFIL, pd.CHAPA: N_CHAPA, pd.CHUMBADOR: N_CHUMBADOR, pd.PORCA: N_CHUMBADOR, pd.CONCRETO: N_CONCRETO, pd.GROUT: N_CONCRETO}
X, Y, Z = np.eye(3)
BOLHA = 1.9                      # raio da bolha dos eixos, em t


# --- vistas -----------------------------------------------------------------------------------------------------------
def na_caixa(corpos, lo, hi) -> list:
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return [c for c in corpos if (c.caixa[1] >= lo).all() and (c.caixa[0] <= hi).all()]


def janela(centro, direita, cima, meia, frente: float, atras: float) -> list:
    """Os seis planos da caixa em volta do centro: meia largura e meia altura (ou pares), à frente e atrás dele."""
    centro, direita, cima = (np.asarray(v, float) for v in (centro, direita, cima))
    para = np.cross(direita, cima)
    (x0, x1), (y0, y1) = (m if isinstance(m, tuple) else (-m, m) for m in meia)
    return [(centro + x0 * direita, direita), (centro + x1 * direita, -direita), (centro + y0 * cima, cima), (centro + y1 * cima, -cima),
            (centro + frente * para, -para), (centro - atras * para, para)]


def caixa_da_janela(centro, direita, cima, meia, frente: float, atras: float):
    direita, cima = np.asarray(direita, float), np.asarray(cima, float)
    para = np.cross(direita, cima)
    (x0, x1), (y0, y1) = (m if isinstance(m, tuple) else (-m, m) for m in meia)
    ps = np.array([np.asarray(centro) + a * direita + b * cima + c * para for a in (x0, x1) for b in (y0, y1) for c in (-atras, frente)])
    return ps.min(0), ps.max(0)


def linhas(f: _Folha, corpos, centro, direita, cima, planos=(), ocultas=None, limpar: bool = True) -> list:
    """A vista dos corpos com a origem no centro, já sem as linhas coladas no papel."""
    direita, cima = np.asarray(direita, float), np.asarray(cima, float)
    ox, oy = float(np.dot(centro, direita)), float(np.dot(centro, cima))
    ls = vs.vista(corpos, direita, cima, planos, max(0.5, QUADRO_MM * f.escala / f.k), ocultas=ocultas)
    ls = [vs.Linha((a.a[0] - ox, a.a[1] - oy), (a.b[0] - ox, a.b[1] - oy), a.oculta, a.cortada, a.corpo) for a in ls]
    return sem_coladas(ls, JUNTO_MM * f.escala / f.k) if limpar else ls


def sem_coladas(ls, perto: float, no_corpo: bool = False) -> list:
    """Sem as linhas paralelas a outra mais longa a menos de `perto` (mm): a solda e o chanfro que no papel viram um borrão. `no_corpo`: também
    as do mesmo corpo, como as da espessura da mesa."""
    # no empate decide a posição: a mesma peça sai sempre com a mesma linha
    ordem = sorted((x for x in ls if math.dist(x.a, x.b) > 1e-6), key=lambda x: (
        x.oculta, -round(math.dist(x.a, x.b), 1), *sorted((round(q[0], 1), round(q[1], 1)) for q in (x.a, x.b))))
    if len(ordem) < 2:
        return ordem
    i, j, ao_longo, _passo, nj, fora = vs.lado_a_lado(np.array([(x.a, x.b) for x in ordem], float), perto, PARALELAS)
    m = (np.abs(fora).max(1) < perto) & (ao_longo.min(1) >= -perto) & (ao_longo.max(1) <= nj + perto)
    junto: dict[int, list] = {}
    for a, b in zip(i[m].tolist(), j[m].tolist()):
        x, y = ordem[a], ordem[b]
        if (y.oculta == x.oculta or not y.oculta) and y.corpo.dono is x.corpo.dono and (no_corpo or y.corpo is not x.corpo):
            junto.setdefault(a, []).append(b)
    fora_da_vista: set[int] = set()
    for a in sorted(junto):
        if any(b not in fora_da_vista for b in junto[a]):
            fora_da_vista.add(a)
    return [x for a, x in enumerate(ordem) if a not in fora_da_vista]


def desenhar(f: _Folha, ls, nivel=None, traco=TRACO_CURTO) -> None:
    for x in ls:
        n = nivel or NIVEL_DO_TIPO.get(x.corpo.tipo, N_PERFIL)
        if x.oculta:
            _tracejar(f, N_OCULTA, f.p(x.a), f.p(x.b), traco)
        else:
            f.reta(n, x.a, x.b)


def reta_tracejada(f: _Folha, nivel: int, a, b, traco=TRACO_CURTO) -> None:
    _tracejar(f, nivel, f.p(a), f.p(b), traco)


# --- parafusos e chumbadores --------------------------------------------------------------------------------------------
_PEGAS = Guardados(1 << 14)                    # MT.2h


def pega(b: mc.Parafuso) -> float:
    """mm entre a cabeça e a porca: o que as chapas e almas atravessadas somam."""
    vivos = mc.moldes(b.pecas)
    return _pega(b) if vivos is None else _PEGAS((b.p.tobytes(), b.d.tobytes(), b.mm, b.ø, *map(id, vivos)), lambda: _pega(b), vivos)


def _pega(b: mc.Parafuso) -> float:
    limite, melhor = b.mm - 0.75 * b.ø, 0.0
    for q in b.pecas:
        for c in q.corpos:
            lo, hi = c.caixa
            m = b.p + b.d * b.mm / 2
            if (m < lo - b.mm / 2 - 1).any() or (m > hi + b.mm / 2 + 1).any():
                continue
            # MT.2h: as faces de través numa conta só; das que o parafuso atravessa, a mais longe
            baixo, alto = mc.alturas(c, b.p, b.d)
            for k in np.flatnonzero((alto - baixo < 0.51) & (alto > melhor) & (baixo <= limite)).tolist():
                h = (c.faces[k] - b.p) @ b.d
                if np.ptp(h) > 0.5 or not melhor < h[0] <= limite:
                    continue
                if _dentro(c.faces[k], b):
                    melhor = float(h[0])
    return melhor or limite - 0.4 * b.ø


def _dentro(face, b: mc.Parafuso) -> bool:
    e = vs.cruz(b.d, X if abs(b.d[0]) < 0.9 else Y)
    e /= np.linalg.norm(e)
    g = vs.cruz(b.d, e)
    x, y = (face - b.p) @ e, (face - b.p) @ g
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    c = (y > 0) != (y1 > 0)
    return bool(np.count_nonzero(x[c] - y[c] * (x1[c] - x[c]) / (y1[c] - y[c]) > 0) % 2)


def parafuso(f: _Folha, b: mc.Parafuso, centro, direita, cima, simples: bool = False) -> None:
    """De lado: cabeça, arruela, haste e porca; de frente: a porca sextavada com a arruela e a haste."""
    direita, cima = np.asarray(direita, float), np.asarray(cima, float)
    np.cross(direita, cima)
    p = np.array([(b.p - centro) @ direita, (b.p - centro) @ cima])
    d = np.array([b.d @ direita, b.d @ cima])
    n, ø = float(np.linalg.norm(d)), b.ø
    if n < 0.35:
        q = p + d * pega(b) / 2
        if simples:
            f.prim(N_FURO, "Círculo", [f.p(q)], raio=0.8 * ø * f.k / 1000)
            return
        for r in (1.0, 0.55, 0.40):
            f.prim(N_FURO, "Círculo", [f.p(q)], raio=r * ø * f.k / 1000)
        f.anel(N_FURO, [(q[0] + 0.92 * ø * math.cos(math.pi * (k / 3 + 1 / 6)), q[1] + 0.92 * ø * math.sin(math.pi * (k / 3 + 1 / 6))) for k in range(6)])
        return
    e = d / n
    g = np.array([-e[1], e[0]])

    def caixa(a, c, w):
        f.anel(N_FURO, [tuple(p + e * s * n + g * t) for s, t in ((a, -w), (c, -w), (c, w), (a, w))])
    k = pega(b)
    if b.cone:                                               # AS.7b: a cabeça embutida, por dentro da chapa
        (boca, alto), oculta = b.cone, lambda s, t: tuple(p + e * s * n + g * t)
        for s in (-1.0, 1.0):
            reta_tracejada(f, N_OCULTA, oculta(0.0, s * boca / 2), oculta(alto, s * ø / 2))
        f.reta(N_FURO, oculta(0.0, -boca / 2), oculta(0.0, boca / 2))
    if simples:
        if not b.cone:
            caixa(-0.62 * ø, 0.0, 0.8 * ø)
        caixa(k, k + ø, 0.8 * ø)
        return
    if not b.cone:
        caixa(-0.62 * ø, 0.0, 0.83 * ø)
    caixa(k, k + 0.15 * ø, 1.0 * ø)
    caixa(k + 0.15 * ø, k + 1.12 * ø, 0.83 * ø)
    for t in (-0.42 * ø, 0.42 * ø):                          # a aresta do sextavado
        f.reta(N_FURO, tuple(p + e * (k + 0.15 * ø) * n + g * t), tuple(p + e * (k + 1.12 * ø) * n + g * t))
    if b.mm > k + 1.2 * ø:
        caixa(k + 1.12 * ø, b.mm, 0.5 * ø)
    for t in (-ø / 2, ø / 2):
        reta_tracejada(f, N_OCULTA, tuple(p + g * t), tuple(p + e * k * n + g * t))


def parafuso_na_vista(f: _Folha, b: mc.Parafuso, centro, direita, cima, corpos) -> None:
    """O `parafuso`, com o que alguma face dos `corpos` esconde em tracejado."""
    desde = len(f.objetos)
    parafuso(f, b, centro, direita, cima)
    feitos, f.objetos[desde:] = f.objetos[desde:], []
    direita, cima = np.asarray(direita, float), np.asarray(cima, float)
    para = np.cross(direita, cima)
    de_frente = math.hypot(float(b.d @ direita), float(b.d @ cima)) < 0.35
    pontas = [float((q - centro) @ para) for q in (b.p - 0.62 * b.ø * b.d, b.p + b.mm * b.d)]
    fundo = max(pontas) if de_frente else sum(pontas) / 2      # de lado, o meio dele
    na_frente = _na_frente(corpos, centro, direita, cima, para, fundo + 0.5, [float(v) for p in (b.p, b.p + b.mm * b.d) for v in ((p - centro) @ direita, (p - centro) @ cima)], 1.2 * b.ø)
    for o in feitos:
        a = o.primitiva
        if a is None or o.nivel != N_FURO or not na_frente or a.tipo not in ("Linha", "Polilinha", "Círculo"):
            f.objetos.append(o)
            continue
        pts = _de_perto(a, 0.25 * f.mm)
        em_mm = np.column_stack([(pts[:, 0] - f.x0) * 1000 / f.k, (pts[:, 1] - f.y0) * 1000 / f.k])
        meios = (em_mm[1:] + em_mm[:-1]) / 2
        some = np.zeros(len(meios), bool)
        for poligono, z in na_frente:
            some |= contains_xy(poligono, meios) & (z(meios) > fundo + 0.5)
        if not some.any():
            f.objetos.append(o)
            continue
        lim = [0, *(np.nonzero(np.diff(some))[0] + 1).tolist(), len(some)]
        for i, j in pairwise(lim):
            if some[i]:
                _tracejar_linha(f, N_OCULTA, pts[i:j + 1], (1.0, 0.6))
            else:
                f.prim(N_FURO, "Polilinha", [tuple(q) for q in pts[i:j + 1].tolist()])


def _na_frente(corpos, centro, direita, cima, para, fundo: float, onde, folga: float) -> list[tuple]:
    """[(contorno na vista, profundidade em cada ponto)] das faces perto do parafuso que passam à frente de `fundo`."""
    lo, hi = np.array([min(onde[0::2]), min(onde[1::2])]) - folga, np.array([max(onde[0::2]), max(onde[1::2])]) + folga
    saida = []
    for c in corpos:
        for fa in c.faces:
            q = fa - centro
            z = q @ para
            n = vs.normal(fa)
            if z.max() <= fundo or abs(float(n @ para)) < 0.02:
                continue
            xy = np.column_stack([q @ direita, q @ cima])
            if (xy.max(0) < lo).any() or (xy.min(0) > hi).any():
                continue
            p = Polygon(xy).buffer(-0.5)                     # a linha em cima da borda se vê
            if not p.is_empty:
                saida.append((p, lambda m, q0=q[0], n=n: (n @ q0 - m[:, 0] * float(n @ direita) - m[:, 1] * float(n @ cima)) / float(n @ para)))
    return saida


def _de_perto(a, passo: float) -> np.ndarray:
    """A linha, o polígono ou o círculo em pontos a no máximo `passo` (m da folha)."""
    if a.tipo == "Círculo":
        n = max(24, math.ceil(2 * math.pi * a.raio / passo))
        t = np.linspace(0.0, 2 * math.pi, n + 1)
        return np.column_stack([a.pontos[0][0] + a.raio * np.cos(t), a.pontos[0][1] + a.raio * np.sin(t)])
    q = np.array(a.pontos, float)
    if a.fechada:
        q = np.vstack([q, q[:1]])
    partes = [np.linspace(i, j, max(1, math.ceil(math.dist(i, j) / passo)) + 1)[:-1] for i, j in pairwise(q)]
    return np.vstack([*partes, q[-1:]])


def _tracejar_linha(f: _Folha, nivel: int, pts, padrao) -> None:
    """O tracejado que segue a curva: em cada lado curto sozinho ele sairia cheio."""
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    a, k = 0.0, 0
    while a < s[-1] - 1e-9:
        b = min(float(s[-1]), a + padrao[k % 2] * f.mm)
        if k % 2 == 0:
            t = [a, *(v for v in s.tolist() if a < v < b), b]
            f.prim(nivel, "Polilinha", [(float(np.interp(v, s, pts[:, 0])), float(np.interp(v, s, pts[:, 1]))) for v in t])
        a, k = b, k + 1


def barra(f: _Folha, pts, d: float, cheia: bool = True, nivel: int = N_CHUMBADOR, roscada: bool = False) -> None:
    """Uma barra dobrada em verdadeira grandeza: as duas bordas e, na rosca, os filetes."""
    pts = [np.asarray(p, float) for p in pts]
    pts = [p for k, p in enumerate(pts) if k == 0 or np.linalg.norm(p - pts[k - 1]) > 1e-3]
    if len(pts) < 2:
        return
    normais = []
    for k in range(len(pts)):
        v = pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]
        v = v / (np.linalg.norm(v) or 1.0)
        normais.append(np.array([-v[1], v[0]]))
    for s in (-d / 2, d / 2):
        q = [tuple(p + n * s) for p, n in zip(pts, normais)]
        if cheia:
            f.prim(nivel, "Polilinha", [f.p(a) for a in q])
        else:
            for a, b in pairwise(q):
                reta_tracejada(f, nivel, a, b, TRACO_CURTO)
    for k in (0, -1):
        f.reta(nivel, tuple(pts[k] - normais[k] * d / 2), tuple(pts[k] + normais[k] * d / 2))
    if roscada:
        falta = passo = 0.45 * f.mm * 1000 / f.k
        for (a, na), (b, nb) in pairwise(list(zip(pts, normais))):
            n, s = float(np.linalg.norm(b - a)), falta
            while s < n:
                c, m = a + (b - a) * s / n, na + (nb - na) * s / n
                f.reta(nivel, tuple(c - m * d / 2), tuple(c + m * d / 2))
                s += passo
            falta = s - n


# --- concreto -----------------------------------------------------------------------------------------------------------
def hachura(f: _Folha, contorno, padrao: str = "Concreto", escala: float = 1.0, furos=(), nivel: int = N_CONCRETO) -> None:
    """O concreto (ou o perfil cortado), com o contorno. `furos`: os vazios, que entram no contorno por uma linha de ligação."""
    pts = list(contorno)
    for furo in furos:
        k = min(range(len(pts)), key=lambda i: math.dist(pts[i], furo[0]))
        j = min(range(len(furo)), key=lambda i: math.dist(pts[k], furo[i]))
        volta = [*furo[j:], *furo[:j], furo[j]]
        if _sentido(volta) == _sentido(pts):
            volta = volta[::-1]
        pts = [*pts[:k + 1], *volta, *pts[k:]]
    f.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[f.p(q) for q in pts], padrao_hachura=padrao, escala_hachura=escala, borda_hachura="Sem borda")))
    for c in (contorno, *furos):
        f.anel(nivel, c)


def _sentido(pts) -> bool:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, [*pts[1:], pts[0]])) > 0


# --- o que já está na folha ---------------------------------------------------------------------------------------------
class Ocupado:
    """Caixas (e linhas) já usadas, em m da folha, para as chamadas e as cotas não caírem em cima."""

    def __init__(self) -> None:
        self.caixas: list[tuple] = []
        self.retas: list[tuple] = []
        self._prontas: dict = {}

    def _matriz(self, nome: str) -> np.ndarray:
        lista = getattr(self, nome)
        n, q = self._prontas.get(nome, (0, np.zeros((0, 4))))
        if n != len(lista):
            q = np.vstack([q, np.array(lista[n:], float).reshape(-1, 4)])
            self._prontas[nome] = (len(lista), q)
        return q

    def caixa(self, *c) -> None:
        self.caixas.append(c)

    def reta(self, a, b) -> None:
        self.retas.append((*a, *b))

    def peso(self, c) -> float:
        """0 = livre; as caixas pesam mais do que as linhas."""
        x0, y0, x1, y1 = c
        v = 0.0
        if self.caixas:
            q = self._matriz("caixas")
            w = np.minimum(q[:, 2], x1) - np.maximum(q[:, 0], x0)
            h = np.minimum(q[:, 3], y1) - np.maximum(q[:, 1], y0)
            v += 10.0 * float((np.clip(w, 0, None) * np.clip(h, 0, None)).sum()) / max((x1 - x0) * (y1 - y0), 1e-9) + 3.0 * int(((w > 0) & (h > 0)).sum())
        return v + self.linhas(c)

    def linhas(self, c) -> int:
        """Quantas linhas do desenho passam pela caixa."""
        return int(_cruzam(_perto(self._matriz("retas"), c), c).sum()) if self.retas else 0

    def pesos(self, caixas) -> list[float]:
        """O `peso` de cada caixa, todas de uma vez (MT.1)."""
        c = np.array(caixas, float).reshape(-1, 4)
        x0, y0, x1, y1 = (c[:, k, None] for k in range(4))
        v = np.zeros(len(c))
        if self.caixas:
            q = self._matriz("caixas")
            w = np.minimum(q[:, 2], x1) - np.maximum(q[:, 0], x0)
            h = np.minimum(q[:, 3], y1) - np.maximum(q[:, 1], y0)
            v += 10.0 * (np.clip(w, 0, None) * np.clip(h, 0, None)).sum(axis=1) / np.maximum((c[:, 2] - c[:, 0]) * (c[:, 3] - c[:, 1]), 1e-9) \
                + 3.0 * ((w > 0) & (h > 0)).sum(axis=1)
        if self.retas:
            r = _perto(self._matriz("retas"), (x0.min(), y0.min(), x1.max(), y1.max()))
            v += _cruzam_todas(r, c)
        return v.tolist()

    def cruza(self, a, b) -> int:
        """Quantas caixas e linhas o trecho a–b atravessa."""
        n = 0
        if self.caixas:
            q = self._matriz("caixas")
            t = np.linspace(0, 1, 9)[1:-1, None]
            p = np.array(a) * (1 - t) + np.array(b) * t
            n += 2 * int(((p[:, None, 0] > q[None, :, 0]) & (p[:, None, 0] < q[None, :, 2]) & (p[:, None, 1] > q[None, :, 1]) & (p[:, None, 1] < q[None, :, 3])).any(0).sum())
        return n


def _perto(r: np.ndarray, c) -> np.ndarray:
    x0, y0, x1, y1 = c
    return r[(np.maximum(r[:, 0], r[:, 2]) >= x0) & (np.minimum(r[:, 0], r[:, 2]) <= x1) & (np.maximum(r[:, 1], r[:, 3]) >= y0) & (np.minimum(r[:, 1], r[:, 3]) <= y1)]


def _cruzam(r: np.ndarray, c) -> np.ndarray:
    """Quais das retas passam por dentro da caixa (recorte de Liang-Barsky)."""
    x0, y0, x1, y1 = c
    d = r[:, 2:] - r[:, :2]
    t0, t1 = np.zeros(len(r)), np.ones(len(r))
    ok = np.ones(len(r), bool)
    for k, (lo, hi) in enumerate(((x0, x1), (y0, y1))):
        parado = np.abs(d[:, k]) < 1e-12
        ok &= ~parado | ((r[:, k] > lo) & (r[:, k] < hi))
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (lo - r[:, k]) / d[:, k], (hi - r[:, k]) / d[:, k]
        a, b = np.where(parado, -np.inf, np.minimum(a, b)), np.where(parado, np.inf, np.maximum(a, b))
        t0, t1 = np.maximum(t0, a), np.minimum(t1, b)
    return ok & (t0 < t1)


def _cruzam_todas(r: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Quantas das retas passam por dentro de cada caixa: o `_cruzam` com todas as caixas juntas."""
    d = r[:, 2:] - r[:, :2]
    ok = np.ones((len(c), len(r)), bool)
    for a, b in ((0, 2), (1, 3)):
        ok &= (np.maximum(r[:, a], r[:, b]) >= c[:, a, None]) & (np.minimum(r[:, a], r[:, b]) <= c[:, b, None])
    t0, t1 = np.zeros(ok.shape), np.ones(ok.shape)
    for k in (0, 1):
        lo, hi, parado = c[:, k, None], c[:, k + 2, None], np.abs(d[:, k]) < 1e-12
        ok &= ~parado | ((r[:, k] > lo) & (r[:, k] < hi))
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (lo - r[:, k]) / d[:, k], (hi - r[:, k]) / d[:, k]
        a, b = np.where(parado, -np.inf, np.minimum(a, b)), np.where(parado, np.inf, np.maximum(a, b))
        t0, t1 = np.maximum(t0, a), np.minimum(t1, b)
    return (ok & (t0 < t1)).sum(axis=1)


# --- chamadas, títulos e símbolos ---------------------------------------------------------------------------------------
def seta_cheia(f: _Folha, nivel: int, a, b, comprimento: float = 1.8) -> None:
    f.prim(nivel, "Linha", [a, b])
    n = math.dist(a, b)
    if n < 1e-9:
        return
    d = ((a[0] - b[0]) / n, (a[1] - b[1]) / n)
    c, w = comprimento * f.mm, 0.28 * comprimento * f.mm
    q = (b[0] + d[0] * c, b[1] + d[1] * c)
    f.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[b, (q[0] - d[1] * w, q[1] + d[0] * w), (q[0] + d[1] * w, q[1] - d[0] * w)], padrao_hachura="Sólida")))


def caixa_do_texto(f: _Folha, textos, fim, sentido: float, altura: float) -> tuple:
    w = max(_largura(t, altura) for t in textos) * f.mm
    h = (len(textos) * 1.65 * altura) * f.mm
    x0 = fim[0] + 0.8 * f.mm if sentido > 0 else fim[0] - 0.8 * f.mm - w
    return x0, fim[1] - h / 2, x0 + w, fim[1] + h / 2


def chamada(f: _Folha, textos, alvo, cotovelo, sentido: float, altura: float = sd.TEXTO_MM, nivel: int = N_MARCA, toco: float = 2.4) -> tuple:
    """O texto ao lado do toco, o cotovelo e a seta no alvo (m da folha). Devolve a caixa do texto."""
    fim = (cotovelo[0] + sentido * toco * f.mm, cotovelo[1])
    c = caixa_do_texto(f, textos, fim, sentido, altura)
    x = c[0] if sentido > 0 else c[2]
    n, desde = len(textos), len(f.objetos)
    for k, t in enumerate(textos):
        f.texto(nivel, t, (x, fim[1] + ((n - 1) / 2 - k) * 1.65 * altura * f.mm), altura_mm=altura, alinhar="esquerda" if sentido > 0 else "direita")
    f.prim(nivel, "Linha", [fim, cotovelo])
    seta_cheia(f, nivel, cotovelo, alvo)
    f.juntar(MARCA, desde)
    return c


def chamada_livre(f: _Folha, oc: Ocupado, textos, alvo, raio: float = 0.0, altura: float = sd.TEXTO_MM, nivel: int = N_MARCA,
                  distancias=(3.5, 5.0, 7.0, 9.5, 12.0, 15.0), preferir=(1.0, -1.0), curto=None) -> tuple:
    """A chamada no primeiro lugar livre em volta do alvo; `raio` (m): do alvo à borda da peça, por onde a seta entra.
    `curto`: o texto de quando `textos` não acha lugar livre."""
    v, *lugar = _lugar_livre(f, oc, textos, alvo, raio, altura, distancias, preferir)
    if v >= 1.0 and curto:
        w, *outro = _lugar_livre(f, oc, curto, alvo, raio, altura, distancias, preferir)
        if w < v:
            textos, lugar = curto, outro
    ponta, cot, s = lugar
    c = chamada(f, textos, ponta, cot, s, altura, nivel)
    oc.caixa(*c)
    oc.reta(ponta, cot)
    return c


def peso_da_chamada(f: _Folha, oc: Ocupado, textos, alvo, preferir=(1.0, -1.0), distancias=(3.5, 5.0, 7.0, 9.5, 12.0, 15.0)) -> float:
    """O do melhor lugar da `chamada_livre` neste alvo; abaixo de 1, o lugar está livre."""
    return _lugar_livre(f, oc, textos, alvo, 0.0, sd.TEXTO_MM, distancias, preferir)[0]


def _lugar_livre(f: _Folha, oc: Ocupado, textos, alvo, raio, altura, distancias, preferir) -> tuple:
    """(peso, ponta, cotovelo, lado) da chamada; abaixo de 1 o lugar está livre."""
    melhor = None
    for n, dist in enumerate(distancias):
        for k in range(16):
            a = math.pi / 8 * k + math.pi / 16
            ux, uy = math.cos(a), math.sin(a)
            ponta = (alvo[0] + raio * ux, alvo[1] + raio * uy)
            cot = (ponta[0] + dist * f.mm * ux, ponta[1] + dist * f.mm * uy)
            s = 1.0 if ux > 0 else -1.0
            c = caixa_do_texto(f, textos, (cot[0] + s * 2.4 * f.mm, cot[1]), s, altura)
            folga = 0.6 * f.mm
            v = oc.peso((c[0] - folga, c[1] - folga, c[2] + folga, c[3] + folga)) + 1.5 * oc.cruza(ponta, cot) + 0.35 * n + \
                0.15 * (1 - (ux * preferir[0] + uy * preferir[1]) / 1.42) + 0.2 * (abs(ux) < 0.25)
            if melhor is None or v < melhor[0]:
                melhor = (v, ponta, cot, s)
        if melhor[0] < 1.0:
            break
    return melhor


def etiqueta(f: _Folha, oc: Ocupado, texto: str, alvo, raio: float, altura: float = sd.TEXTO_MM, nivel: int = N_MARCA) -> None:
    """O nome do nó na moldura, no lugar livre mais perto dele; afastado, com a linha até o nó. `raio` (m): do nó à borda da peça."""
    w, h = (_largura(texto, altura) / 2 + 0.9) * f.mm, (altura / 2 + 0.8) * f.mm
    melhor = None
    for n, dist in enumerate((0.8, 2.0, 3.5, 5.0, 6.5, 8.0, 10.0, 12.0, 15.0, 18.0)):
        for k in range(32):
            a = math.pi / 16 * k + math.pi / 4
            ux, uy = math.cos(a), math.sin(a)
            borda = min(w / max(abs(ux), 1e-9), h / max(abs(uy), 1e-9))              # do centro da moldura à borda, nesta direção
            d = raio + dist * f.mm + borda
            c = (alvo[0] + d * ux, alvo[1] + d * uy)
            v = oc.peso((c[0] - w, c[1] - h, c[0] + w, c[1] + h)) + 0.3 * n + (0.7 * oc.cruza(alvo, c) if n > 1 else 0.0)
            if melhor is None or v < melhor[0] - 1e-9:
                melhor = (v, c, n, (alvo[0] + (d - borda) * ux, alvo[1] + (d - borda) * uy))
        if melhor[0] < 0.3 * (n + 1):
            break
    _v, c, n, ponta = melhor
    f.texto(nivel, texto, c, altura_mm=altura)
    f.prim(nivel, "Polilinha", [(c[0] - w, c[1] - h), (c[0] + w, c[1] - h), (c[0] + w, c[1] + h), (c[0] - w, c[1] + h)], fechada=True)
    oc.caixa(c[0] - w, c[1] - h, c[0] + w, c[1] + h)
    if n > 1:
        f.prim(nivel, "Linha", [ponta, tuple(alvo)])
        oc.reta(ponta, alvo)


def titulo(f: _Folha, texto: str, p, escala: int | None = None, altura: float = TITULO_DETALHE_MM, nivel: int = N_TITULO, sob: str = "") -> None:
    """O título sublinhado com a escala embaixo e, se há, `sob` depois dela, uma linha embaixo da outra, a partir da esquerda."""
    x, y = p
    w = _largura(texto, altura) * f.mm
    f.texto(nivel, texto, (x, y), altura_mm=altura, alinhar="esquerda")
    baixo = y - (altura / 2 + 1.0) * f.mm
    f.prim(nivel, "Linha", [(x - 0.8 * f.mm, baixo), (x + w + 0.8 * f.mm, baixo)])
    f.texto(N_QUADRO, f"Escala: 1/{escala or f.escala}", (x, baixo - 1.8 * f.mm), alinhar="esquerda")
    for k, linha in enumerate(sob.splitlines()):
        f.texto(N_QUADRO, linha, (x, baixo - (5.2 + 3.4 * k) * f.mm), alinhar="esquerda")


def nivel_el(f: _Folha, p, cota_mm: float, nome: str = "", sentido: float = 1.0, comprimento: float = 9.0) -> None:
    """«EL. +206,84» sobre a linha do nível, com o triângulo meio cheio e o nome do nível embaixo."""
    x, y = p
    t = f.t
    texto = f"EL. {round(cota_mm / 1000, 2) + 0.0:+.2f}".replace(".", ",").replace("EL,", "EL.")
    w = max(_largura(texto, sd.TEXTO_MM), _largura(f"({nome})", sd.TEXTO_MM) if nome else 0) * f.mm
    fim = x + sentido * max(comprimento * t, w + 3.4 * t)
    f.prim(N_COTA, "Linha", [(x, y), (fim, y)])
    a = x + sentido * 1.6 * t
    f.prim(N_COTA, "Polilinha", [(a - 0.9 * t, y + 1.3 * t), (a + 0.9 * t, y + 1.3 * t), (a, y)], fechada=True)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_COTA, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[(a, y + 1.3 * t), (a + 0.9 * t, y + 1.3 * t), (a, y)], padrao_hachura="Sólida")))
    onde, lado = (a + sentido * 1.4 * t, "esquerda" if sentido > 0 else "direita")
    f.texto(N_COTA, texto, (onde, y + 1.1 * t), alinhar=lado)
    if nome:
        f.texto(N_COTA, f"({nome})", (onde, y - 1.1 * t), alinhar=lado)


def marca_de_vista(f: _Folha, ponta, direcao, letra: str) -> None:
    """O triângulo cheio que aponta para o que se vê, com a letra no círculo da base."""
    t = f.t
    (x, y), (dx, dy) = ponta, direcao
    base = (x - 2.0 * t * dx, y - 2.0 * t * dy)
    q = [ponta, (base[0] - 2.0 * t * dy, base[1] + 2.0 * t * dx), (base[0] + 2.0 * t * dy, base[1] - 2.0 * t * dx)]
    r = 1.15 * t
    c = (base[0] - 0.0 * dx, base[1] - 0.0 * dy)
    # o triângulo sem a parte do círculo
    from shapely.geometry import Point, Polygon
    cheio = Polygon(q).difference(Point(*c).buffer(r, 24))
    for g in getattr(cheio, "geoms", [cheio]):
        if g.area > 0.01 * t * t:
            f.objetos.append(dd.ObjetoDesenho(nivel=N_CORTE, anotacao=DesenhoPlanta(
                tipo="Hachura", pontos=list(g.exterior.coords)[:-1], padrao_hachura="Sólida", borda_hachura="Sem borda")))
    f.prim(N_CORTE, "Polilinha", q, fechada=True)
    f.prim(N_CORTE, "Círculo", [c], raio=r)
    f.texto(N_CORTE, letra, c)


def marca_do_corte(f: _Folha, oc: Ocupado, a, b, letra: str, olha=None) -> None:
    """As duas pontas do plano do corte com o triângulo para onde se olha; sem `olha`, à esquerda de quem vai de `a` para `b`."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    olha = np.array([-d[1], d[0]]) if olha is None else np.asarray(olha, float)
    for p, s in ((a, 1.0), (b, -1.0)):
        f.prim(N_CORTE, "Linha", [tuple(p), tuple(p + s * d * 4.0 * f.mm)])
        marca_de_vista(f, tuple(p + olha * 4.2 * f.t), tuple(olha), letra)
        c = p + olha * 3.0 * f.mm
        oc.caixa(*c - 5.0 * f.mm, *c + 5.0 * f.mm)


def quadro_tracejado(f: _Folha, textos, centro) -> None:
    """A nota em caixa tracejada: «VER DETALHES NOS DESENHOS…»."""
    w = max(_largura(x, 2.5) for x in textos) * f.mm + 6 * f.mm
    h = (len(textos) * 4.2 + 2.4) * f.mm
    x, y = centro
    q = [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]
    for a, b in zip(q, [*q[1:], q[0]]):
        _tracejar(f, N_QUADRO, a, b, TRACO_CURTO)
    for k, t in enumerate(textos):
        f.texto(N_QUADRO, t, (x, y + ((len(textos) - 1) / 2 - k) * 4.2 * f.mm), altura_mm=2.5)


def legenda(f: _Folha, prefixo: str, canto) -> None:
    """«LEGENDA  * = …», com o canto de cima à esquerda dado."""
    if not prefixo:
        return
    x, y = canto
    w, h = (max(_largura(f"* = {prefixo}", 2.5), _largura("LEGENDA", 2.5)) + 8) * f.mm, 5.0 * f.mm
    for k, t in enumerate(("LEGENDA", f"* = {prefixo}")):
        y0 = y - k * h
        f.prim(N_QUADRO, "Polilinha", [(x, y0), (x + w, y0), (x + w, y0 - h), (x, y0 - h)], fechada=True)
        f.texto(N_QUADRO, t, (x + w / 2, y0 - h / 2), altura_mm=2.5)


# --- cotas ----------------------------------------------------------------------------------------------------------------
def vao_na_planta(f: _Folha, oc: Ocupado, nivel: int, nivel_do_texto: int, nome: str, pontas) -> str:
    """As diagonais do vão (`pontas`: a–b e c–d, na folha) e, no meio, o nome e as medidas. Devolve o texto quando ele não cabe ali."""
    a, b, c, d = (np.asarray(p, float) for p in pontas)
    m, (largo, alto) = (a + b) / 2, abs(b - a)
    linhas = [nome, f"{_mm(1000 * largo)} × {_mm(1000 * alto)}"]
    w, h = max(_largura(t, sd.TEXTO_MM) for t in linhas) * f.mm / 2 + 0.5 * f.mm, 4.0 * f.mm
    cabe = w < 0.48 * largo and h < 0.45 * alto
    for p, r in ((a, b), (c, d)):                            # interrompidas em volta do texto
        meia = (r - p) / 2
        u = min(w / abs(meia[0]), h / abs(meia[1])) if cabe else 0.0
        for ponta, lado in ((p, -1.0), (r, 1.0)):
            f.prim(nivel, "Linha", [tuple(ponta), tuple(m + lado * u * meia)])
    oc.caixa(*np.minimum(a, b), *np.maximum(a, b))
    if not cabe:
        return " ".join(linhas)
    for k, t in enumerate(linhas):
        f.texto(nivel_do_texto, t, (m[0], m[1] + (1.9 - 3.8 * k) * f.mm))
    return ""


def corrente(f: _Folha, valores, onde: float, em_pe: bool = False, pes=None, oc: Ocupado | None = None, medidas=None, por_fora: bool = False,
             alem: bool = False, para_dentro: bool = False) -> None:
    """Cotas encadeadas em m da folha, na linha x = onde (`em_pe`) ou y = onde, com os números em mm. `pes`: {valor: de onde sobe a linha de
    chamada}. `medidas`: {valor: mm na peça}, onde a peça tem trechos interrompidos. O número que não cabe fica na outra fila, com a linha até o
    vão, no meio dele; com `por_fora`, o da primeira e o da última cota vão além da ponta, sobre a linha estendida, como nas bases do projeto de exemplo; com
    `alem`, do lado de lá da linha de cota, longe das linhas de chamada (só onde não há nada depois da corrente); `para_dentro`: o
    de cada ponta recua para dentro da corrente, quando outra começa onde esta acaba."""
    vs_ = []
    for v in sorted(valores):
        if not vs_ or v - vs_[-1] > 0.0015:
            vs_.append(v)
    if len(vs_) < 2:
        return
    q = (lambda s, o: (o, s)) if em_pe else (lambda s, o: (s, o))
    ang = math.pi / 2 if em_pe else 0.0
    fora = -1.0 if em_pe else 1.0
    desde = len(f.objetos)
    a, b = vs_[0], vs_[-1]
    f.prim(N_COTA, "Linha", [q(a - 1.0 * f.mm, onde), q(b + 1.0 * f.mm, onde)])
    for v in vs_:
        f.prim(N_COTA, "Linha", [_som(q(v, onde), (-0.8 * f.mm, -0.8 * f.mm)), _som(q(v, onde), (0.8 * f.mm, 0.8 * f.mm))])
        pe = (pes or {}).get(v)
        if pe is None:
            f.prim(N_COTA, "Linha", [q(v, onde - 1.2 * f.mm), q(v, onde + 1.2 * f.mm)])
        else:
            s = 1.0 if onde > pe else -1.0
            fim = q(v, onde + s * 1.2 * f.mm)
            f.prim(N_COTA, "Linha", [comeco_da_chamada(q(v, pe), fim, f.mm), fim])
    vaos = []
    for x, y in pairwise(vs_):
        mm = abs(medidas[y] - medidas[x]) if medidas else 1000 * (y - x)
        texto = _mm(mm) if f.com_meio and mm < 1000.0 else f"{mm:.0f}"
        w = _largura(texto, sd.TEXTO_MM) * f.mm
        vaos.append(((x + y) / 2, w, texto, w > (y - x) - 0.2 * f.mm))
    if por_fora:
        for k, para, ponta in ((0, -1.0, a), (len(vaos) - 1, 1.0, b))[:len(vaos)]:
            _m, w, texto, sobe = vaos[k]
            if not sobe:
                continue
            f.texto(N_COTA, texto, q(ponta + para * (w / 2 + 1.2 * f.mm), onde + fora * 1.5 * f.mm), angulo=ang)
            f.prim(N_COTA, "Linha", [q(ponta + para * f.mm, onde), q(ponta + para * (w + 1.6 * f.mm), onde)])
            if oc is not None:
                p0, p1 = q(ponta, onde), q(ponta + para * (w + 1.6 * f.mm), onde + fora * 2.8 * f.mm)
                oc.caixa(min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1]))
            vaos[k] = None
        vaos = [v for v in vaos if v is not None]
    # o número fica no meio do trecho; o que não cabe, na outra fila, também no meio: só se afasta, por igual, de outro que encoste nele
    grupos: list[list] = []
    for m, w, _texto, sobe in vaos:
        if not sobe:
            continue
        grupos.append([[m], [w]])
        while len(grupos) > 1 and _de_ponta_a_ponta(grupos[-2], f.mm)[1] + 0.8 * f.mm > _de_ponta_a_ponta(grupos[-1], f.mm)[0]:
            ms, ws = grupos.pop()
            grupos[-1] = [[*grupos[-1][0], *ms], [*grupos[-1][1], *ws]]
    lugares = []
    for g in grupos:
        s, ate = _de_ponta_a_ponta(g, f.mm)
        if para_dentro:
            s = max(s - max(ate - b + 0.5 * f.mm, 0.0), a + 0.5 * f.mm)
        for w in g[1]:
            lugares.append(s + w / 2)
            s += w + 0.8 * f.mm
    for m, w, texto, sobe in vaos:
        if sobe:
            d, lado, lugar = 3.6 * f.mm, fora, lugares.pop(0)
            if alem and pes:
                d, lado = 1.8 * f.mm, 1.0 if onde > next(iter(pes.values())) else -1.0
            f.texto(N_COTA, texto, q(lugar, onde + lado * (1.5 * f.mm + d)), angulo=ang)
            f.prim(N_COTA, "Linha", [q(m, onde), q(lugar, onde + lado * (d + 0.1 * f.mm))])
        else:
            f.texto(N_COTA, texto, q(m, onde + fora * 1.5 * f.mm), angulo=ang)
        if oc is not None:
            p0, p1 = q(m - w / 2, onde), q(m + w / 2, onde + fora * 2.8 * f.mm)
            oc.caixa(min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1]))
    f.juntar(COTA, desde)
    if oc is not None:
        oc.reta(q(a, onde), q(b, onde))
        for v in vs_:
            if (pes or {}).get(v) is not None:
                oc.reta(q(v, pes[v]), q(v, onde))


def _de_ponta_a_ponta(grupo, mm: float) -> tuple[float, float]:
    """O começo e o fim dos números do grupo, encostados e centrados no meio dos trechos deles."""
    ms, ws = grupo
    meio, w = sum(ms) / len(ms), sum(ws) + 0.8 * mm * (len(ws) - 1)
    return meio - w / 2, meio + w / 2


def _som(a, b):
    return a[0] + b[0], a[1] + b[1]


def angulo(f: _Folha, vertice, inicio: float, fim: float, raio: float, texto: str | None = None) -> tuple:
    """A cota do ângulo entre duas direções (rad), com o arco, os tiques e o número por fora. Devolve o centro do texto."""
    x, y = vertice
    varr = fim - inicio
    from estructo.desenho.detalhes_tipicos import Primitiva
    f.objetos.append(dd.ObjetoDesenho(nivel=N_COTA, primitiva=Primitiva("Arco", [(x, y)], raio=raio, inicio=min(inicio, fim), varredura=abs(varr))))
    for a in (inicio, fim):
        p = (x + raio * math.cos(a), y + raio * math.sin(a))
        f.prim(N_COTA, "Linha", [_som(p, (-0.7 * f.mm, -0.7 * f.mm)), _som(p, (0.7 * f.mm, 0.7 * f.mm))])
    m = (inicio + fim) / 2
    c = (x + (raio + 1.8 * f.mm) * math.cos(m), y + (raio + 1.8 * f.mm) * math.sin(m))
    g = (m - math.pi / 2 + math.pi / 2) % math.pi - math.pi / 2
    f.texto(N_COTA, texto or f"{abs(math.degrees(varr)):.0f}°", c, angulo=g)
    return c


# --- eixos ----------------------------------------------------------------------------------------------------------------
def eixos(f: _Folha, lista, caixa, alem, oc: Ocupado | None = None) -> None:
    """Os eixos tracejados com a bolha nas duas pontas, `alem` (m; ou os quatro: esquerda, baixo, direita, cima) para fora da caixa."""
    a, b, c, d = alem if isinstance(alem, tuple) else (alem,) * 4
    x0, y0, x1, y1 = caixa[0] - a, caixa[1] - b, caixa[2] + c, caixa[3] + d
    r = BOLHA * f.t
    for nome, (px, py), (dx, dy) in lista:
        ts = sorted((q - o) / d for o, d, qs in ((px, dx, (x0, x1)), (py, dy, (y0, y1))) if abs(d) > 1e-6 for q in qs)
        a, b = (ts[0], ts[-1]) if len(ts) == 2 else (ts[1], ts[2])
        p, q = (px + dx * a, py + dy * a), (px + dx * b, py + dy * b)
        _tracejar(f, N_EIXO, p, q, EIXO_LONGO)
        if oc is not None:
            oc.reta(p, q)
        for w, s in ((p, -1.0), (q, 1.0)):
            c = (w[0] + s * dx * r, w[1] + s * dy * r)
            f.prim(N_EIXO, "Círculo", [c], raio=r)
            f.texto(N_EIXO, nome, c, altura_mm=3.0 if len(nome) < 3 else 2.2)


def ortogonais(lista) -> tuple[list, list]:
    """([(x, nome)] dos eixos em pé, [(y, nome)] dos deitados)."""
    xs = sorted({(round(p[0], 4), n) for n, p, d in lista if abs(d[0]) < 1e-6})
    ys = sorted({(round(p[1], 4), n) for n, p, d in lista if abs(d[1]) < 1e-6})
    return xs, ys
