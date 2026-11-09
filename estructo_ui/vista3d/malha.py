"""Malha de triângulos e arestas dos prismas da `Cena3D` (I.3). Só numpy: sem VTK e sem Qt.

Cada prisma vira o contorno (e os furos) embaixo e em cima, as paredes de cada anel e as arestas de contorno do
sólido: os anéis de baixo e de cima e uma aresta vertical por vértice. As coordenadas ficam em precisão dupla, como o
VTK as recebe (capturas da I.2: em coordenadas UTM o float32 deforma o modelo).
"""
from __future__ import annotations

from dataclasses import dataclass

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


def malha_de_prismas(prismas) -> Malha:
    pts, tris, ares, elem = [], [], [], []
    base = 0
    for k, p in enumerate(prismas):
        aneis = _aneis(p)
        planta, tampa = triangular(aneis[0], aneis[1:])
        n = len(planta)
        xy = np.asarray(planta, dtype=np.float64)
        v = np.empty((2 * n, 3))
        v[:n, :2], v[:n, 2] = xy, p.z0
        v[n:, :2], v[n:, 2] = xy, p.z1
        t = [(base + c, base + b, base + a) for a, b, c in tampa]              # fundo, visto de baixo
        t += [(base + n + a, base + n + b, base + n + c) for a, b, c in tampa]  # topo
        inicio = 0
        for anel in aneis:
            m = len(anel)
            for i in range(m):
                a, b = base + inicio + i, base + inicio + (i + 1) % m
                t += [(a, b, b + n), (a, b + n, a + n)]
                ares += [(a, b), (a + n, b + n), (a, a + n)]
            inicio += m
        pts.append(v)
        tris += t
        elem += [k] * len(t)
        base += 2 * n
    if not pts:
        vazio = np.zeros((0, 3))
        return Malha(vazio, np.zeros((0, 3), dtype=np.int64), np.zeros((0, 2), dtype=np.int64),
                     np.zeros(0, dtype=np.int64))
    return Malha(np.concatenate(pts), np.asarray(tris, dtype=np.int64), np.asarray(ares, dtype=np.int64),
                 np.asarray(elem, dtype=np.int64))
