"""Malha de triângulos e arestas dos prismas da `Cena3D` (I.3). Só numpy: sem VTK e sem Qt.

No domínio desde 04/12/2026 (era `estructo_ui/vista3d/malha.py`, que continua reexportando): o viewer para o cliente
(`estructo.bim.viewer`) desenha as mesmas malhas e as mesmas arestas da vista 3D, sem cópia da regra.

Cada prisma vira o contorno (e os furos) embaixo e em cima, as paredes de cada anel e as arestas de contorno do
sólido: os anéis de baixo e de cima e uma aresta vertical por vértice. As coordenadas ficam em precisão dupla, como o
VTK as recebe (capturas da I.2: em coordenadas UTM o float32 deforma o modelo).
"""
from __future__ import annotations

import logging
import math
import threading
from collections import OrderedDict
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from estructo.geometria import poligonos as pg
from estructo.geometria.triangulacao import (  # noqa: F401 (triangular: reexportado)
    triangular,
    triangular_aneis,
    triangular_tela,
)
from estructo.geometria.basicas import anel_aberto as _aberto

ANGULO_QUINA = 20.0           # graus: mudança de direção a partir da qual o vértice é dobra (aresta vertical)
COS_ANGULO_QUINA = math.cos(math.radians(ANGULO_QUINA))


@dataclass
class Malha:
    pontos: np.ndarray        # (V, 3) float64
    triangulos: np.ndarray    # (T, 3) int64, anti-horários vistos de fora
    arestas: np.ndarray       # (A, 2) int64
    elemento: np.ndarray      # (T,) int64: índice do prisma de cada triângulo na lista recebida


def _aneis(prisma) -> list[list[tuple[float, float]]]:
    """Contorno anti-horário e furos horários (as paredes saem para fora do sólido nos dois)."""
    contorno = _aberto(prisma.contorno)
    if pg.area_assinada(contorno) < 0:
        contorno.reverse()
    furos = []
    for f in prisma.furos:
        f = _aberto(f)
        if pg.area_assinada(f) > 0:
            f.reverse()
        furos.append(f)
    return [contorno] + furos


def _quinas(anel) -> list[bool]:
    """Vértices onde o contorno muda de direção. Num vértice alinhado (o recorte dos encontros deixa vários na borda
    da laje) a parede continua plana e uma aresta vertical ali seria linha fantasma na face (pedido do Eng. Rodrigo de
    27/11/2026: sem linhas fantasmas). 28/11/2026 (capturas lado a lado): como no Trimble, aresta só na dobra viva,
    acima de ANGULO_QUINA; a estaca e o pilar circular (polígono de 48 lados, 7,5° por vértice) saíam escuros de
    tantas verticais, e no Trimble são lisos."""
    m = len(anel)
    saida = []
    for i in range(m):
        x0, y0 = anel[i - 1]
        x1, y1 = anel[i]
        x2, y2 = anel[(i + 1) % m]
        ax, ay, bx, by = x1 - x0, y1 - y0, x2 - x1, y2 - y1
        na, nb = (ax * ax + ay * ay) ** 0.5, (bx * bx + by * by) ** 0.5
        if na < 1e-9 or nb < 1e-9:
            saida.append(False)
            continue
        cosseno = (ax * bx + ay * by) / (na * nb)
        saida.append(cosseno < COS_ANGULO_QUINA)
    return saida


def parede_curva(p) -> bool:
    """Prisma com parede lisa curva (algum vértice que muda de direção abaixo de ANGULO_QUINA, como a estaca e o
    pilar circular): sem aresta vertical, o contorno dele na tela vem da silhueta (28/11/2026, como no Trimble).
    IU.F142 (20/12/2026): guardada pelo valor da planta, como `_tampa`: a montagem de um lote da vista 3D passava por
    todos os prismas dele a cada comando (mover pilar no TÉRREO da OBRA-7 importada: ~600 prismas, ~20 ms)."""
    if len(getattr(p, "vertices", ())) or getattr(p, "perfil", "") and _laminado(p.perfil):
        return False
    try:
        return _parede_curva_da_planta(p.contorno, p.furos)
    except TypeError:                        # planta que não serve de chave (listas): a conta direta
        return _parede_curva_aneis(_aneis(p))


def _laminado(perfil: str) -> bool:
    """MET.33: no laminado as quinas já dão o contorno; a silhueta só redesenharia os raios entre a alma e a mesa a cada giro da câmera."""
    from estructo.modelo.perfis_metalicos import CANTONEIRA, T_LAMINADO, U_LAMINADO, W_HP, catalogo
    p = catalogo().get(perfil)
    return p is not None and p.familia in (W_HP, U_LAMINADO, CANTONEIRA, T_LAMINADO)


@lru_cache(maxsize=1 << 17)
def _parede_curva_da_planta(contorno, furos) -> bool:
    return _parede_curva_aneis(_aneis(_Planta(contorno, furos)))


def _parede_curva_aneis(aneis) -> bool:
    for anel in aneis:
        m = len(anel)
        for i in range(m):
            x0, y0 = anel[i - 1]
            x1, y1 = anel[i]
            x2, y2 = anel[(i + 1) % m]
            ax, ay, bx, by = x1 - x0, y1 - y0, x2 - x1, y2 - y1
            na, nb = (ax * ax + ay * ay) ** 0.5, (bx * bx + by * by) ** 0.5
            if na > 1e-9 and nb > 1e-9 and abs(ax * by - ay * bx) / (na * nb) > 1e-3 \
                    and (ax * bx + ay * by) / (na * nb) >= COS_ANGULO_QUINA:
                return True
    return False


def _convexa(anel, i: int) -> bool:
    """Quina convexa de um anel anti-horário (vira para a esquerda)."""
    x0, y0 = anel[i - 1]
    x1, y1 = anel[i]
    x2, y2 = anel[(i + 1) % len(anel)]
    return (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1) > 0


class _Planta:
    __slots__ = ("contorno", "furos")

    def __init__(self, contorno, furos) -> None:
        self.contorno, self.furos = contorno, furos


@lru_cache(maxsize=1 << 16)
def _tampa(contorno, furos) -> tuple:
    """Anéis e triangulação da planta de um prisma, pelo valor da planta (11/12/2026, modelador sem travar: a laje de
    900 cubetas repetida nos pavimentos tipo mudava só de cota e era triangulada de novo em cada um). Nada do que sai
    daqui é alterado por quem recebe."""
    aneis = _aneis(_Planta(contorno, furos))
    # 07/12/2026 (OBRA-2): contorno com auto-interseção abaixo de 1 µm sai pelos trapézios em vez de derrubar a vista
    planta, tampa = triangular_tela(aneis[0], aneis[1:])     # I1b: só malha de tela (ver triangular_tela)
    return aneis, planta, tampa


# I1b (fluidez, 11/12/2026): 20 mil não cabia a OBRA-7 (25,7 mil prismas na vista): percorrida em ordem, a memória
# LRU menor que a lista perdia todas, e cada comando refazia as malhas do edifício inteiro
@lru_cache(maxsize=1 << 17)
def _peca(p) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pontos, triângulos e arestas de um prisma, com índices locais (a partir de 0). Guardada por prisma: refazer
    um lote com um elemento mudado só triangula esse (latência do G05A, J.7). Os arrays não são alterados depois.
    Sólido de volumetria (N.2): a malha pronta e as arestas vivas que vêm com ele."""
    if len(getattr(p, "vertices", ())):
        return (np.asarray(p.vertices, dtype=np.float64).reshape(-1, 3),
                np.asarray(p.triangulos, dtype=np.int64).reshape(-1, 3),
                np.asarray(p.arestas, dtype=np.int64).reshape(-1, 2))
    aneis, planta, tampa = _tampa(p.contorno, p.furos)
    n = len(planta)
    xy = np.asarray(planta, dtype=np.float64)
    v = np.empty((2 * n, 3))
    v[:n, :2], v[:n, 2] = xy, p.z0
    v[n:, :2], v[n:, 2] = xy, p.z1
    t = [(c, b, a) for a, b, c in tampa]              # fundo, visto de baixo
    t += [(n + a, n + b, n + c) for a, b, c in tampa]  # topo
    ares = []
    inicio = 0
    # P.14b: sólido sob a capa (nervuras, vazios): sem o anel de cima e sem as verticais internas, que chegam ao fundo
    # da capa e apareceriam através dela em vista rasante; ficam o anel de baixo e as verticais do contorno da laje
    coberto = getattr(p, "topo_coberto", False)
    for k, anel in enumerate(aneis):
        m = len(anel)
        # 27/11/2026 (sem linhas fantasmas): sob a capa, só as quinas convexas do contorno da laje (o canto vivo da
        # borda, que vai até o fundo da nervura); as reentrantes e as do furo ficavam como traços através da capa
        convexas = coberto and k == 0 and p.tipo == "Laje"
        verticais = not coberto or convexas
        quinas = _quinas(anel)
        emendas = getattr(p, "emendas", frozenset())
        for i in range(m):
            a, b = inicio + i, inicio + (i + 1) % m
            t += [(a, b, b + n), (a, b + n, a + n)]
            if (k, i, "z0") not in emendas:
                ares.append((a, b))
            if not coberto and (k, i, "z1") not in emendas:
                ares.append((a + n, b + n))
            if verticais and quinas[i] and (not convexas or _convexa(anel, i)):
                ares.append((a, a + n))
        inicio += m
    return v, np.asarray(t, dtype=np.int64).reshape(-1, 3), np.asarray(ares, dtype=np.int64).reshape(-1, 2)


_MALHAS: OrderedDict = OrderedDict()     # J.7: as vistas 3D abertas montam os mesmos lotes a cada comando
_MALHAS_MAX = 64
# MS.4 (11/12/2026, modelador sem travar): a vista na tela monta as malhas novas noutra linha (`RendererVTK`); a
# memória é lida e gravada pelas duas
_TRAVA_MALHAS = threading.Lock()


def malha_de_prismas(prismas) -> Malha:
    """Malha única dos prismas. As últimas ficam guardadas pela identidade dos prismas (a entrada guarda os próprios
    prismas, então um id não é reaproveitado enquanto ela existe): cada vista 3D aberta pede a mesma (latência do
    G05A, J.7). Quem recebe não altera os arrays (o VTK copia). Pode rodar fora da linha da interface (MS.4): os
    prismas são imutáveis e as memórias de baixo (`_peca`, `_tampa`) são `lru_cache`."""
    prismas = tuple(prismas)
    chave = tuple(map(id, prismas))
    with _TRAVA_MALHAS:
        guardada = _MALHAS.get(chave)
        if guardada is not None:
            _MALHAS.move_to_end(chave)
            return guardada[1]
    m = _malha_de_prismas(prismas)
    with _TRAVA_MALHAS:
        _MALHAS[chave] = (prismas, m)
        if len(_MALHAS) > _MALHAS_MAX:
            _MALHAS.popitem(last=False)
    return m


def malha_guardada(prismas) -> bool:
    """A malha destes prismas (os mesmos objetos, na mesma ordem) já está pronta na memória."""
    with _TRAVA_MALHAS:
        return tuple(map(id, prismas)) in _MALHAS


_LOG = logging.getLogger(__name__)
_PECA_VAZIA = (np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64), np.zeros((0, 2), dtype=np.int64))


def _peca_ou_vazia(p) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """07/12/2026 (OBRA-2): a peça que não se deixa triangular sai vazia (e vai para o registro) em vez de derrubar a
    vista inteira; os índices de `Malha.elemento` continuam apontando para a lista recebida."""
    try:
        return _peca(p)
    except Exception:                                   # noqa: BLE001 (falha isolada nunca derruba a vista)
        _LOG.exception("vista 3D: peça %s (%s) sem malha", getattr(p, "id", "?"), getattr(p, "tipo", "?"))
        return _PECA_VAZIA


def _malha_de_prismas(prismas) -> Malha:
    from estructo.prioridade import ceder              # M11: noutra linha, cede a vez à tela entre as peças
    pecas = []
    for p in prismas:
        ceder()
        pecas.append(_peca_ou_vazia(p))
    if not pecas:
        vazio = np.zeros((0, 3))
        return Malha(vazio, np.zeros((0, 3), dtype=np.int64), np.zeros((0, 2), dtype=np.int64),
                     np.zeros(0, dtype=np.int64))
    nv = np.fromiter((len(v) for v, _t, _a in pecas), dtype=np.int64, count=len(pecas))
    nt = np.fromiter((len(t) for _v, t, _a in pecas), dtype=np.int64, count=len(pecas))
    na = np.fromiter((len(a) for _v, _t, a in pecas), dtype=np.int64, count=len(pecas))
    bases = np.concatenate(([0], np.cumsum(nv)[:-1]))
    # uma soma só para todos os deslocamentos (J.7: centenas de somas pequenas custavam mais que a conta)
    tris = np.concatenate([t for _v, t, _a in pecas]) + np.repeat(bases, nt)[:, None]
    ares = np.concatenate([a for _v, _t, a in pecas]) + np.repeat(bases, na)[:, None]
    elem = np.repeat(np.arange(len(pecas), dtype=np.int64), nt)
    return Malha(np.concatenate([v for v, _t, _a in pecas]), tris, ares, elem)
