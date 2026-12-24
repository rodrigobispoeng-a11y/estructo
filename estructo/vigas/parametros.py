"""Critérios de cálculo das vigas e tabelas da NBR 6118:2023 (+ Emenda 1 de 2026) usadas nelas (`parametros.py` do
VigaCalc, D-281). Os valores padrão são os do app; vão para a Central de critérios no V.9 (P.8a). O fator tf → kN do
app (`kn_por_tf` = 10) não vem: no Estructo ele fica na borda de leitura (D-17). Sem Qt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# ---------------------------------------------------------------- seções

RETANGULAR, SECAO_T = "retangular", "T"

# ---------------------------------------------------------------- aços

ACOS = {"CA-50": 500.0, "CA-60": 600.0}
BITOLAS_MM = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0)


def area_barra(phi_mm: float) -> float:
    """Área da seção de uma barra (cm²)."""
    return math.pi * phi_mm ** 2 / 400.0


# ---------------------------------------------------------------- critérios


@dataclass(frozen=True)
class SecaoBruta:
    """PRE.6d (D-2923): o que a armadura mínima (17.3.5.2.1) usa da seção real da peça pré-moldada, no lugar da T equivalente."""
    w_inf: float                     # cm³
    w_sup: float
    area: float                      # cm²
    fctk_sup: float                  # MPa, do concreto da peça


@dataclass(frozen=True)
class Criterios:
    """Critérios de cálculo. Cada campo é uma escolha de projeto onde a norma deixa opção; os
    valores padrão são os do planejamento (seção 9)."""

    gama_f: float = 1.4              # majoração das ações (NBR 8681, combinação normal)
    gama_c: float = 1.4              # 12.4.1
    gama_s: float = 1.15             # 12.4.1
    es: float = 210_000.0            # MPa, 8.3.5
    md_min: bool = True              # D3: As,min por Md,min (17.3.5.2.1), não pela Tabela 17.3
    rho_min_abs: float = 0.0015      # 17.3.5.2.1: taxa mínima absoluta
    rho_max: float = 0.04            # 17.3.5.2.4: As + As' ≤ 4 % Ac
    peca: SecaoBruta | None = None   # PRE.6d: a seção bruta da peça pré-moldada; None: a do cálculo
    # D-2251 (13/12/2026): taxa mínima absoluta sobre bw·h também na seção T, como a calculadora de flexão do TQS V26
    # (regra do Eng. Rodrigo de 13/12: padrão = escolha do TQS); False = sobre a área total da T (Ac, 17.3.5.2.1)
    as_min_t_pela_alma: bool = True
    # D-2250 (13/12/2026): abertura de fissuras = a MAIOR das duas expressões de 17.3.3.2, como a calculadora de
    # fissuras do TQS V26; False = a menor (texto do item 17.3.3.2)
    wk_maior: bool = True
    # VI.11k (D-2305, 14/12/2026): no apoio extremo, a mesa do negativo (só pesa na armadura mínima, W0 da fibra de cima)
    # com «a» = o dobro da zona de negativos lida nos 13 pontos do vão, como o CAD/Vigas do TQS V26
    # (`dimensionamento.zona_negativa_extremo`); False = a T do próprio vão (D-1631). O edifício liga pelo critério
    # `vigas_mesa_apoio_extremo`; a calculadora de viga fica com a T do vão
    mesa_apoio_extremo_tqs: bool = False
    # VI.11z2 (D-2323): nessa leitura, os 13 pontos entre os eixos efetivos dos apoios (a mín(t/2; 0,3·h) da face, como
    # a VGESFS do TQS); False = entre os eixos. Critério `vigas_mesa_extremo_eixo_efetivo`
    mesa_extremo_eixo_efetivo: bool = False
    # VI.11z36 (D-2323): o «a» pelo vão do eixo efetivo do apoio extremo ao eixo do outro apoio (RELGER do TQS);
    # False = de eixo a eixo. Critério `vigas_mesa_extremo_a_eixo_efetivo`
    mesa_extremo_a_eixo_efetivo: bool = False
    # VI.11d2s6 (D-2620): a mesa do vão extremo com a = 0,60·ℓ (momentos nas duas pontas, 14.6.2.2) quando o negativo do
    # apoio extremo passa de b·h²/180 (tf, cm) em todas as combinações, como o CAD/Vigas do TQS
    # (`dimensionamento.mesas_pelo_momento_do_extremo`); False = sempre 0,75·ℓ. Critério `vigas_mesa_extremo_pelo_momento`
    mesa_extremo_pelo_momento: bool = False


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
