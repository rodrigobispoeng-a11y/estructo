"""Vento na marquise e na cobertura isolada por outras normas, no lugar da NBR 6123 (VN.8, D-4094 a D-4096), como o Notus oferece. Sem Qt; m, kN/m².

Coeficientes das duas faces somadas, positivos para baixo. Lidos na tela do Notus em 27/12/2026; os da ASCE 7-16 sobem até os de um exemplo publicado."""
from __future__ import annotations

import math

from estructo.cargas.vento_cobertura import ForaDaTabela
from estructo.cargas.vento_dinamico import velocidade_de_projeto

NBR, ASCE, ASNZS, EUROCODE = "nbr", "asce", "asnzs", "eurocode"
NORMAS = {NBR: "NBR 6123:2023", ASCE: "ASCE 7-16", ASNZS: "AS/NZS 1170.2", EUROCODE: "Eurocode, EN 1991-1-4"}


def _entre(x: float, x0: float, x1: float, y0: float, y1: float) -> float:
    return y0 + (min(max(x, x0), x1) - x0) / (x1 - x0) * (y1 - y0)


# --- ASCE 7-16, 30.11: GCpn da marquise ------------------------------------------------------------------------------
ALTURA_ASCE = 18.3                                             # m, 60 pés: a 30.11 é dos edifícios baixos
INCLINACAO_PLANA = 10.0                                        # graus: acima disto, aviso nas duas normas
AREAS_ASCE = (0.9, 9.3)                                        # m²: 10 e 100 pés²
ASCE_PARA_BAIXO = (0.90, 0.65)
ASCE_PARA_CIMA = ((0.5, (-0.60, -0.50)), (0.9, (-0.85, -0.65)), (1.0, (-1.40, -1.10)))      # hc/he até


def asce(razao: float, area: float) -> tuple[float, float]:
    """(para baixo, para cima) com hc/he e a área que carrega a peça."""
    cima = next(c for ate, c in ASCE_PARA_CIMA if razao <= ate + 1e-9)
    return _entre(area, *AREAS_ASCE, *ASCE_PARA_BAIXO), _entre(area, *AREAS_ASCE, *cima)


# --- AS/NZS 1170.2, Apêndice D: Cp,n da marquise ---------------------------------------------------------------------
KL_BORDA = 2.0                                                 # fator local das telhas e fixações junto das bordas
ASNZS_MINIMO = -1.5


def asnzs(razao: float, esbeltez: float) -> tuple[float, float]:
    """(para baixo, para cima) com hc/h e hc/wc; a linha muda em 0,5."""
    if razao < 0.5 - 1e-9:
        return (_entre(razao, 0.1, 0.2, 1.2, 0.7) if razao < 0.2 else _entre(razao, 0.2, 0.5, 0.7, 0.4)), -0.2
    meio, topo = (max(ASNZS_MINIMO, -(0.3 + k * esbeltez)) for k in (0.2, 0.6))
    if razao <= 0.75:
        return _entre(razao, 0.5, 0.75, 0.5, 0.4), _entre(razao, 0.5, 0.75, -0.3, meio)
    return _entre(razao, 0.75, 1.0, 0.4, 0.2), _entre(razao, 0.75, 1.0, meio, topo)


# --- EN 1991-1-4, 7.3: cobertura isolada de duas águas ---------------------------------------------------------------
# inclinação → maior e, sem e com obstrução (φ = 0 e 1), menor: Cf da estrutura e cp,net das zonas A, B, C e D
_EN = {5: ((0.3, 0.6, 1.8, 1.3, 0.4), (-0.6, -0.6, -1.4, -1.4, -1.1), (-1.3, -1.3, -2.0, -1.8, -1.5)),
       10: ((0.4, 0.7, 1.8, 1.4, 0.4), (-0.7, -0.7, -1.5, -1.4, -1.4), (-1.3, -1.3, -2.0, -1.8, -1.8)),
       15: ((0.4, 0.9, 1.9, 1.4, 0.4), (-0.8, -0.9, -1.7, -1.4, -1.8), (-1.3, -1.3, -2.2, -1.6, -2.1)),
       20: ((0.6, 1.1, 1.9, 1.5, 0.4), (-0.9, -1.2, -1.8, -1.4, -2.0), (-1.3, -1.4, -2.2, -1.6, -2.1)),
       25: ((0.7, 1.2, 1.9, 1.6, 0.5), (-1.0, -1.4, -1.9, -1.4, -2.0), (-1.3, -1.4, -2.0, -1.5, -2.0)),
       30: ((0.9, 1.3, 1.9, 1.6, 0.7), (-1.0, -1.4, -1.9, -1.4, -2.0), (-1.3, -1.4, -1.8, -1.4, -2.0))}
ZONAS_EN = {"A": "meio das águas", "B": "faixas das duas pontas", "C": "faixas dos dois beirais", "D": "faixa da cumeeira"}
TERRENOS_EN = {"I": (0.003, 1.0), "II": (0.05, 2.0), "III": (0.3, 5.0), "IV": (1.0, 10.0), "V": (1.0, 10.0)}      # categoria da NBR → z0 e z mínimo


def eurocode(inclinacao: float, obstrucao: bool) -> tuple[tuple[float, float], dict[str, tuple[float, float]]]:
    """(maior, menor) do Cf e, por zona, do cp,net; entre as linhas, linear. Com obstrução, o menor entre ϕ = 0 e ϕ = 1: a sotavento dela ϕ volta a 0."""
    if not 5.0 <= inclinacao <= 30.0:
        raise ForaDaTabela("pelo Eurocode, a cobertura isolada de duas águas vai de 5° a 30° de inclinação")
    baixo = min(25, int(inclinacao // 5) * 5)
    maior, livre, cheia = ([_entre(inclinacao, baixo, baixo + 5, a, b) for a, b in zip(_EN[baixo][k], _EN[baixo + 5][k])] for k in range(3))
    pares = list(zip(maior, map(min, livre, cheia) if obstrucao else livre))
    return pares[0], dict(zip(ZONAS_EN, pares[1:]))


def pico_do_eurocode(v0: float, s1: float, s3: float, z: float, categoria: str) -> float:
    """Pressão de pico qp (4.3 a 4.5), da velocidade média de 10 min (NBR 6123:2023, 9.2); ar com 1,25 kg/m³, como na EN."""
    z0, minimo = TERRENOS_EN[categoria]
    logaritmo = math.log(max(z, minimo) / z0)
    media = velocidade_de_projeto(v0, s1, s3) * 0.19 * (z0 / 0.05) ** 0.07 * logaritmo
    return (1.0 + 7.0 / (min(s1, 1.0) * logaritmo)) * 0.5 * 1.25 * media ** 2 / 1000.0
