"""Hachura de concreto em planta (pedido do Eng. Rodrigo, 21/11/2026, para as sapatas no modo de plotagem): pequenos
triângulos e pontos espalhados, como o padrão AR-CONC dos CADs. Sem Qt.

Posições determinísticas (o mesmo desenho a cada redesenho e em cada máquina): uma grade de passo `passo` ancorada na
origem do modelo; em cada célula um número pseudoaleatório (mistura inteira das coordenadas da célula) decide se há
triângulo, ponto ou nada, o deslocamento dentro da célula e o giro do triângulo. Só entra o que cabe inteiro dentro do
polígono. Medidas em m do modelo (o chamador converte de mm de papel pela escala).
"""
from __future__ import annotations

import math
from collections.abc import Sequence

from estructo.geometria import poligonos as pg

Ponto = tuple[float, float]
FRACAO_TRIANGULOS = 0.30       # das células
FRACAO_PONTOS = 0.45


def _aleatorio(i: int, j: int, k: int) -> float:
    """Número em [0, 1) a partir de três inteiros (mistura de 32 bits, estável entre execuções)."""
    h = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791)
    h &= 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0x5BD1E995) & 0xFFFFFFFF
    h ^= h >> 15
    return h / 2 ** 32


def marcas(poligono: Sequence[Ponto], passo: float, tamanho: float) -> tuple[list[tuple[Ponto, Ponto, Ponto]],
                                                                              list[Ponto]]:
    """(triângulos, pontos) dentro do polígono. `passo`: lado da célula; `tamanho`: lado do triângulo."""
    if passo <= 0 or tamanho <= 0 or len(poligono) < 3:
        return [], []
    xs, ys = [p[0] for p in poligono], [p[1] for p in poligono]
    triangulos: list[tuple[Ponto, Ponto, Ponto]] = []
    pontos: list[Ponto] = []
    r = tamanho / math.sqrt(3)                          # raio do triângulo equilátero de lado `tamanho`
    for i in range(math.floor(min(xs) / passo), math.ceil(max(xs) / passo) + 1):
        for j in range(math.floor(min(ys) / passo), math.ceil(max(ys) / passo) + 1):
            sorte = _aleatorio(i, j, 1)
            cx = (i + 0.15 + 0.7 * _aleatorio(i, j, 2)) * passo
            cy = (j + 0.15 + 0.7 * _aleatorio(i, j, 3)) * passo
            if sorte < FRACAO_TRIANGULOS:
                giro = 2 * math.pi * _aleatorio(i, j, 4)
                tri = tuple((cx + r * math.cos(giro + k * 2 * math.pi / 3), cy + r * math.sin(giro + k * 2 * math.pi / 3))
                            for k in range(3))
                if all(pg.ponto_no_poligono(q, poligono) == pg.DENTRO for q in tri):
                    triangulos.append(tri)              # type: ignore[arg-type]
            elif sorte < FRACAO_TRIANGULOS + FRACAO_PONTOS:
                if pg.ponto_no_poligono((cx, cy), poligono) == pg.DENTRO:
                    pontos.append((cx, cy))
    return triangulos, pontos
