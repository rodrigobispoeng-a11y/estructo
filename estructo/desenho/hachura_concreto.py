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


# 13/12/2026 (Eng. Rodrigo: «adicione mais variação nela, misturando indicação de agregado graúdo e miúdo»): por
# célula, um sorteio entre pedra graúda (polígono irregular de 4 a 5 lados), triângulo médio, triângulo miúdo e
# grupo de 1 a 3 grãos de areia de tamanhos diferentes. As frações e tamanhos são relativos ao `tamanho` (lado do
# triângulo médio) e ao `ponto` (raio do grão de areia médio). A pedra graúda fica no miolo da célula, para não
# encostar na vizinha.
FRACAO_GRAUDO, FRACAO_MEDIO, FRACAO_MIUDO, FRACAO_AREIA = 0.12, 0.20, 0.18, 0.38
GRAUDO = (1.8, 2.4)            # × tamanho: o diâmetro da pedra graúda
MEDIO = (0.8, 1.1)             # × tamanho: lado do triângulo médio
MIUDO = (0.4, 0.6)             # × tamanho: lado do triângulo miúdo
AREIA = (0.6, 1.5)             # × ponto: raio de cada grão


def marcas_variadas(poligono: Sequence[Ponto], passo: float, tamanho: float, ponto: float
                    ) -> tuple[list[tuple[Ponto, ...]], list[tuple[Ponto, float]]]:
    """(polígonos, grãos (centro, raio)) dentro do polígono: agregado graúdo e miúdo misturados. Determinístico."""
    if passo <= 0 or tamanho <= 0 or ponto <= 0 or len(poligono) < 3:
        return [], []
    xs, ys = [p[0] for p in poligono], [p[1] for p in poligono]
    pedras: list[tuple[Ponto, ...]] = []
    graos: list[tuple[Ponto, float]] = []

    def dentro(q) -> bool:
        return pg.ponto_no_poligono(q, poligono) == pg.DENTRO

    def entre(faixa, u) -> float:
        return faixa[0] + (faixa[1] - faixa[0]) * u

    for i in range(math.floor(min(xs) / passo), math.ceil(max(xs) / passo) + 1):
        for j in range(math.floor(min(ys) / passo), math.ceil(max(ys) / passo) + 1):
            sorte = _aleatorio(i, j, 11)
            giro = 2 * math.pi * _aleatorio(i, j, 14)
            if sorte < FRACAO_GRAUDO:
                cx = (i + 0.4 + 0.2 * _aleatorio(i, j, 12)) * passo
                cy = (j + 0.4 + 0.2 * _aleatorio(i, j, 13)) * passo
                raio = min(entre(GRAUDO, _aleatorio(i, j, 15)) * tamanho / 2, 0.4 * passo)
                n = 4 + (1 if _aleatorio(i, j, 16) < 0.5 else 0)
                forma = tuple((cx + raio * (0.6 + 0.4 * _aleatorio(i, j, 20 + k)) * math.cos(giro + 2 * math.pi * k / n),
                               cy + raio * (0.6 + 0.4 * _aleatorio(i, j, 20 + k)) * math.sin(giro + 2 * math.pi * k / n))
                              for k in range(n))
                if all(dentro(q) for q in forma):
                    pedras.append(forma)
                continue
            cx = (i + 0.15 + 0.7 * _aleatorio(i, j, 12)) * passo
            cy = (j + 0.15 + 0.7 * _aleatorio(i, j, 13)) * passo
            if sorte < FRACAO_GRAUDO + FRACAO_MEDIO + FRACAO_MIUDO:
                faixa = MEDIO if sorte < FRACAO_GRAUDO + FRACAO_MEDIO else MIUDO
                r = entre(faixa, _aleatorio(i, j, 15)) * tamanho / math.sqrt(3)
                tri = tuple((cx + r * math.cos(giro + k * 2 * math.pi / 3), cy + r * math.sin(giro + k * 2 * math.pi / 3))
                            for k in range(3))
                if all(dentro(q) for q in tri):
                    pedras.append(tri)
            elif sorte < FRACAO_GRAUDO + FRACAO_MEDIO + FRACAO_MIUDO + FRACAO_AREIA:
                for k in range(1 + int(3 * _aleatorio(i, j, 17)) % 3):
                    gx = cx + (_aleatorio(i, j, 30 + k) - 0.5) * 0.3 * passo
                    gy = cy + (_aleatorio(i, j, 40 + k) - 0.5) * 0.3 * passo
                    if dentro((gx, gy)):
                        graos.append(((gx, gy), entre(AREIA, _aleatorio(i, j, 50 + k)) * ponto))
    return pedras, graos
