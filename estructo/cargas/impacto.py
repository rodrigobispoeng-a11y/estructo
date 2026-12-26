"""Impacto de veículos em pilares de estacionamento (frente de cargas, 22/11/2026, pedido do Eng. Rodrigo; D-465).

NBR 6120:2019, Tabela 14 (forças horizontais de impacto em pilares adjacentes a vias), citada pelo número:

    proteção                         Fx (kN)   Fy (kN)   altura H de aplicação
    sem proteção                       200       100        1,0 m
    guia com h ≤ 15 cm                 150        75        1,0 m
    guia com 15 cm < h ≤ 50 cm         100        50        1,0 m

As forças decrescem linearmente com a distância d do pilar à via e são nulas a 10,0 m:  F(d) = F · (1 − d/10) para
d < 10 m. Com barreira de altura acima de 50 cm, a barreira resiste ao impacto e o pilar não precisa ser verificado
(forças nulas aqui).

Hipóteses (D-465): Fx na direção do tráfego e Fy perpendicular a ela, no plano horizontal; as duas NÃO simultâneas
(cada uma é um caso: «Impacto X» e «Impacto Y»), aplicadas no eixo do pilar a H = 1,0 m acima do piso da planta.
"""
from __future__ import annotations

import math

from estructo.modelo.elementos import PROTECOES_IMPACTO

FORCAS_TABELA_14 = {PROTECOES_IMPACTO[0]: (200.0, 100.0), PROTECOES_IMPACTO[1]: (150.0, 75.0),
                    PROTECOES_IMPACTO[2]: (100.0, 50.0), PROTECOES_IMPACTO[3]: (0.0, 0.0)}
ALTURA_APLICACAO = 1.0          # m acima do piso (Tabela 14)
DISTANCIA_NULA = 10.0           # m
CASOS_IMPACTO = ("Impacto X", "Impacto Y")


def fator_distancia(d: float) -> float:
    """1 − d/10 entre 0 e 10 m; 0 a partir de 10 m."""
    if not math.isfinite(d) or d < 0.0:
        raise ValueError("distância do pilar à via inválida")
    return max(0.0, 1.0 - d / DISTANCIA_NULA)


def forcas(protecao: str, distancia: float) -> tuple[float, float]:
    """(Fx, Fy) em kN pela Tabela 14, reduzidas pela distância."""
    fx, fy = FORCAS_TABELA_14[protecao]
    f = fator_distancia(distancia)
    return fx * f, fy * f


def vetores(impacto) -> dict[str, tuple[float, float, float]]:
    """{caso: força global (kN)}: Fx ao longo do tráfego (ângulo θ a partir de +x), Fy perpendicular (θ + 90°)."""
    fx, fy = forcas(impacto.protecao, float(impacto.distancia))
    t = math.radians(float(impacto.angulo))
    c, s = math.cos(t), math.sin(t)
    return {CASOS_IMPACTO[0]: (fx * c, fx * s, 0.0), CASOS_IMPACTO[1]: (-fy * s, fy * c, 0.0)}
