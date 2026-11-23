"""Critérios de cálculo do FNSvigas (valores padrão, editáveis na página Critérios) e tabelas
da NBR 6118:2026 usadas nas vigas.

Os valores padrão seguem as decisões da seção 9 do PLANEJAMENTO.md. Sem Streamlit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

VERSAO = "2.0.0"

# ---------------------------------------------------------------- seções

RETANGULAR, SECAO_T = "retangular", "T"
NOME_SECAO = {RETANGULAR: "Retangular", SECAO_T: "Seção T (mesa superior)"}

# ---------------------------------------------------------------- aços

ACOS = {"CA-50": 500.0, "CA-60": 600.0}
BITOLAS_MM = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0)


def area_barra(phi_mm: float) -> float:
    """Área da seção de uma barra (cm²)."""
    return math.pi * phi_mm ** 2 / 400.0


# ---------------------------------------------------------------- critérios


@dataclass(frozen=True)
class Criterios:
    """Critérios de cálculo. Cada campo é uma escolha de projeto onde a norma deixa opção; os
    valores padrão são os do planejamento (seção 9)."""

    kn_por_tf: float = 10.0          # D2: conversão de tf para kN
    gama_f: float = 1.4              # majoração das ações (NBR 8681, combinação normal)
    gama_c: float = 1.4              # 12.4.1
    gama_s: float = 1.15             # 12.4.1
    es: float = 210_000.0            # MPa, 8.3.5
    md_min: bool = True              # D3: As,min por Md,min (17.3.5.2.1), não pela Tabela 17.3
    rho_min_abs: float = 0.0015      # 17.3.5.2.1: taxa mínima absoluta
    rho_max: float = 0.04            # 17.3.5.2.4: As + As' ≤ 4 % Ac


PADRAO = Criterios()

# Tabela 17.3: taxas mínimas de armadura de flexão (%), CA-50, d/h = 0,8, seção retangular.
# Usada só com Criterios.md_min = False e na conferência dos testes.
TABELA_17_3 = {
    20: 0.150, 25: 0.150, 30: 0.150, 35: 0.164, 40: 0.179, 45: 0.194,
    50: 0.208, 55: 0.211, 60: 0.219, 65: 0.226, 70: 0.233, 75: 0.239,
    80: 0.245, 85: 0.251, 90: 0.256,
}


def rho_min_tabela(fck: float) -> float:
    """Taxa mínima da Tabela 17.3 (fração de Ac), interpolada entre as classes."""
    classes = sorted(TABELA_17_3)
    f = min(max(fck, classes[0]), classes[-1])
    for lo, hi in zip(classes, classes[1:]):
        if lo <= f <= hi:
            r = TABELA_17_3[lo] + (TABELA_17_3[hi] - TABELA_17_3[lo]) * (f - lo) / (hi - lo)
            return r / 100.0
    return TABELA_17_3[classes[-1]] / 100.0

# ---------------------------------------------------------------- largura colaborante (14.6.2.2)

# distância a entre pontos de momento nulo, em fração do vão ℓ do tramo
TRAMOS = {
    "biapoiado": (1.00, "Simplesmente apoiado (a = ℓ)"),
    "uma_extremidade": (0.75, "Momento em uma só extremidade (a = 0,75ℓ)"),
    "duas_extremidades": (0.60, "Momentos nas duas extremidades (a = 0,60ℓ)"),
    "balanco": (2.00, "Tramo em balanço (a = 2ℓ)"),
}
# laje de cada lado da viga
SEM_LAJE, LAJE_INTERNA, LAJE_BALANCO = "sem_laje", "interna", "balanco"
LADOS = {
    SEM_LAJE: "Sem laje",
    LAJE_INTERNA: "Laje até outra viga (b2 = vão livre)",
    LAJE_BALANCO: "Laje em balanço (b4 = balanço)",
}

# ---------------------------------------------------------------- durabilidade (seção 7)

# Tabela 7.1: classe mínima do concreto armado por classe de agressividade ambiental (MPa)
FCK_MIN_CAA = {"I": 20.0, "II": 25.0, "III": 30.0, "IV": 40.0}
# Tabela 7.2: cobrimento nominal de vigas de concreto armado, com Δc = 10 mm (cm)
CNOM_VIGA_CAA = {"I": 2.5, "II": 3.0, "III": 4.0, "IV": 5.0}
DELTA_C_REDUZIDO = 0.5   # cm, redução permitida com controle de qualidade rígido (7.4.7.4)

# ---------------------------------------------------------------- dimensões mínimas

BW_MIN = 12.0            # cm, largura mínima das vigas (13.2.2)
BW_MIN_EXCECAO = 10.0    # cm, mínimo absoluto em casos excepcionais (13.2.2 a e b)
BETA_FL = 0.40           # Tabela 15.1, seções retangulares, T e I (estabilidade lateral)
