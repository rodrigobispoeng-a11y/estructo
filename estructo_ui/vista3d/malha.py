"""Malha de triângulos e arestas dos prismas da `Cena3D` (I.3). Só numpy: sem VTK e sem Qt.

Cada prisma vira o contorno (e os furos) embaixo e em cima, as paredes de cada anel e as arestas de contorno do
sólido: os anéis de baixo e de cima e uma aresta vertical por vértice. As coordenadas ficam em precisão dupla, como o
VTK as recebe (capturas da I.2: em coordenadas UTM o float32 deforma o modelo).
"""
from __future__ import annotations

from dataclasses import dataclass
from collections import OrderedDict
from functools import lru_cache

import numpy as np

from estructo.geometria import poligonos as pg
from estructo.geometria.triangulacao import triangular


@dataclass
class Malha:
    pontos: np.ndarray        # (V, 3) float64
    triangulos: np.ndarray    # (T, 3) int64, anti-horários vistos de fora
    arestas: np.ndarray       # (A, 2) int64
    elemento: np.ndarray      # (T,) int64: índice do prisma de cada triângulo na lista recebida


def _aberto(anel) -> list[tuple[float, float]]:
    pts = [tuple(map(float, p)) for p in anel]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts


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


@lru_cache(maxsize=20000)
def _peca(p) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pontos, triângulos e arestas de um prisma, com índices locais (a partir de 0). Guardada por prisma: refazer
    um lote com um elemento mudado só triangula esse (latência do G05A, J.7). Os arrays não são alterados depois.
    Sólido de volumetria (N.2): a malha pronta e as arestas vivas que vêm com ele."""
    if getattr(p, "vertices", ()):
        return (np.asarray(p.vertices, dtype=np.float64).reshape(-1, 3),
                np.asarray(p.triangulos, dtype=np.int64).reshape(-1, 3),
                np.asarray(p.arestas, dtype=np.int64).reshape(-1, 2))
    aneis = _aneis(p)
    planta, tampa = triangular(aneis[0], aneis[1:])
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
        verticais = not coberto or (k == 0 and p.tipo == "Laje")
        for i in range(m):
            a, b = inicio + i, inicio + (i + 1) % m
            t += [(a, b, b + n), (a, b + n, a + n)]
            ares.append((a, b))
            if not coberto:
                ares.append((a + n, b + n))
            if verticais:
                ares.append((a, a + n))
        inicio += m
    return v, np.asarray(t, dtype=np.int64).reshape(-1, 3), np.asarray(ares, dtype=np.int64).reshape(-1, 2)


_MALHAS: OrderedDict = OrderedDict()     # J.7: as vistas 3D abertas montam os mesmos lotes a cada comando
_MALHAS_MAX = 64


def malha_de_prismas(prismas) -> Malha:
    """Malha única dos prismas. As últimas ficam guardadas pela identidade dos prismas (a entrada guarda os próprios
    prismas, então um id não é reaproveitado enquanto ela existe): cada vista 3D aberta pede a mesma (latência do
    G05A, J.7). Quem recebe não altera os arrays (o VTK copia)."""
    prismas = tuple(prismas)
    chave = tuple(map(id, prismas))
    guardada = _MALHAS.get(chave)
    if guardada is not None:
        _MALHAS.move_to_end(chave)
        return guardada[1]
    m = _malha_de_prismas(prismas)
    _MALHAS[chave] = (prismas, m)
    if len(_MALHAS) > _MALHAS_MAX:
        _MALHAS.popitem(last=False)
    return m


def _malha_de_prismas(prismas) -> Malha:
    pecas = [_peca(p) for p in prismas]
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
