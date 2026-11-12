"""K.9b1 (D-113, D-115): geometria do lance de escada. Sem Qt e sem cálculo de esforço.

Hipóteses (D-115):
- número de espelhos n = desnível / espelho (inteiro; a validação exige que feche a 5 mm); o lance tem n − 1 pisos em
  planta, porque o último espelho sobe para o piso de chegada (patamar ou planta);
- a laje do lance segue a linha dos degraus: tg α = espelho / piso; espessura `h` medida na perpendicular à rampa;
- peso próprio por m² em projeção horizontal: γ · (h / cos α + e / 2), laje inclinada mais o triângulo médio dos
  degraus (Araújo, Curso de Concreto Armado, v. 4, cap. de escadas); volume = (h / cos α + e / 2) × comprimento da
  linha de subida × largura. As pontas da laje (corte vertical ou perpendicular) ficam fora, diferença de ordem h²;
- cargas lançadas valem na área em projeção horizontal (comprimento × largura).
"""
from __future__ import annotations

import math

TOL_DESNIVEL = 0.005        # m: n espelhos têm de fechar o desnível a 5 mm
TOL_PISO = 0.01             # m: linha de subida diferente de (n − 1) pisos a mais de 1 cm dá aviso


def subida(e) -> float:
    """m: do pé ao topo (desnível do pé menos o do topo, os dois positivos para baixo)."""
    return float(e.desnivel_inicio) - float(e.desnivel_fim)


def numero_de_espelhos(e) -> int:
    return int(round(subida(e) / float(e.espelho))) if e.espelho else 0


def comprimento(e) -> float:
    """m: comprimento da linha de subida em planta."""
    return math.dist(e.pontos[0], e.pontos[1]) if len(e.pontos) == 2 else 0.0


def direcao(e) -> tuple[float, float]:
    (x0, y0), (x1, y1) = e.pontos
    c = comprimento(e)
    return (x1 - x0) / c, (y1 - y0) / c


def um_sobre_cos(e) -> float:
    """1 / cos α com tg α = espelho / piso."""
    return math.sqrt(1.0 + (float(e.espelho) / float(e.piso)) ** 2)


def espessura_media(e) -> float:
    """m: espessura equivalente em projeção horizontal, h / cos α + e / 2."""
    return float(e.espessura) * um_sobre_cos(e) + float(e.espelho) / 2


def area_projetada(e) -> float:
    return comprimento(e) * float(e.largura)


def volume(e) -> float:
    return espessura_media(e) * area_projetada(e)


def contorno(e) -> list[tuple[float, float]]:
    """Retângulo do lance em planta: a linha de subida no meio da largura (anti-horário a partir do pé, à direita)."""
    (x0, y0), (x1, y1) = e.pontos
    ux, uy = direcao(e)
    nx, ny = -uy * e.largura / 2, ux * e.largura / 2
    return [(x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny), (x0 + nx, y0 + ny)]


def degraus(e) -> list[tuple[list[tuple[float, float]], int]]:
    """Os n − 1 degraus em planta, do pé ao topo: (retângulo, k), cada um com o piso dividido igualmente pelo
    comprimento da linha de subida (que a validação confere com os pisos)."""
    n = numero_de_espelhos(e)
    if n < 2:
        return []
    (x0, y0), _ = e.pontos
    ux, uy = direcao(e)
    passo = comprimento(e) / (n - 1)
    nx, ny = -uy * e.largura / 2, ux * e.largura / 2
    saida = []
    for k in range(n - 1):
        a = (x0 + ux * passo * k, y0 + uy * passo * k)
        b = (x0 + ux * passo * (k + 1), y0 + uy * passo * (k + 1))
        saida.append(([(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)],
                      k))
    return saida
