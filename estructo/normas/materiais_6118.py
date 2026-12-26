"""Propriedades de materiais pela NBR 6118 (concreto e aço passivo). Sem Qt.

Fórmulas da NBR 6118, item 8.2 (concreto) e 8.3 (aço), por perfil de norma do edifício.
Conferido em 07/11/2026 no texto da NBR 6118:2023 com a Emenda 1:2026 enviado pelo Eng. Rodrigo
(docs/DUVIDAS.md, D-01 e D-03): 8.2.2, 8.2.8 e 8.3.5 são iguais aos da 2014; mudam no 8.2.5 a
expressão de fct,m acima de C50 e, no 8.2.5 e no 8.2.8, a divisão das faixas (até 50 MPa e acima de
50 MPa, sem intervalo sem expressão). A Emenda 1:2026 não altera esses itens.
Unidades: MPa e kN/m³.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# NBR 6118 8.2.8 (2014 e 2023): αE pelo tipo de agregado graúdo
ALFA_E = {"basalto ou diabásio": 1.2, "granito ou gnaisse": 1.0, "calcário": 0.9, "arenito": 0.7}
AGREGADO_PADRAO = "granito ou gnaisse"

FCK_MINIMO, FCK_MAXIMO = 20.0, 90.0     # 8.2.1: classes C20 a C90 (NBR 8953, grupos I e II)
# Só no perfil 2014: 8.2.5 e 8.2.8 cobrem até C50 e a partir de C55, sem expressão entre os dois.
# Hipótese conservadora (DUVIDAS D-03): esse intervalo aberto é rejeitado no perfil 2014. Na 2023
# as faixas são fck ≤ 50 MPa e fck > 50 MPa, sem intervalo indefinido.
FAIXA_INDEFINIDA = (50.0, 55.0)
PERFIL_2014 = "NBR 6118:2014"
# Perfil padrão dos projetos (CLAUDE.md: NBR 6118:2023 com a Emenda 1:2026). Os motores portados que não recebem o perfil
# do edifício usam este (D-570, D-571: a 2023 também acima de C50, decisão do Eng. Rodrigo de 23/11/2026).
NORMA_PADRAO = "NBR 6118:2023"


def perfil_2014(norma: str) -> bool:
    return norma.startswith(PERFIL_2014)


def fck_em_faixa_indefinida(fck: float, norma: str) -> bool:
    """True se o fck cai entre C50 e C55 no perfil 2014 (DUVIDAS D-03)."""
    return perfil_2014(norma) and FAIXA_INDEFINIDA[0] < fck < FAIXA_INDEFINIDA[1]
ES_ACO_PASSIVO = 210_000.0              # MPa, 8.3.5
PESO_ESPECIFICO_CONCRETO_ARMADO = 25.0  # kN/m³, 8.2.2
PESO_ESPECIFICO_ACO = 78.5              # kN/m³, 8.3.3 (massa específica 7850 kg/m³)
CATEGORIAS_ACO = {"CA-25": 250.0, "CA-50": 500.0, "CA-60": 600.0}   # fyk em MPa, NBR 7480 / 6118 8.3.1

# D-2429/D-2430 (VI.11c2u/v, 21/12/2026): o TQS guarda fck e fyk em kgf/cm² (C30 = 300, CA-50 = 5000) e os converte
# com g = 9,80665 m/s²: 10 kgf/cm² = 0,980665 MPa (C30 = 29,42 MPa, CA-50 = 490,3 MPa). Só no cálculo, com os critérios
# `*_materiais_kgf_tqs`; os valores da classe (8.2.1, 8.3.5) seguem no detalhe e nas tabelas por classe.
FATOR_KGF_TQS = 0.980665


def _classe_em_kgf_tqs(valor: float, passo: float) -> float:
    """O valor de classe (múltiplo exato de `passo` em MPa) × 0,980665; outro valor fica como está."""
    n = round(valor / passo)
    return n * passo * FATOR_KGF_TQS if abs(valor - n * passo) < 1e-9 else valor


def fck_kgf_tqs(fck: float) -> float:
    """MPa: o fck de classe como o TQS o usa (C30 → 300 kgf/cm² → 29,42 MPa); fck fora de classe inteira fica."""
    return _classe_em_kgf_tqs(fck, 1.0)


def classe_do_fck_kgf_tqs(fck: float) -> float:
    """MPa: a classe de que `fck_kgf_tqs` saiu (68,64655 → 70); 0 se o valor não é uma classe convertida."""
    n = round(fck / FATOR_KGF_TQS)
    return float(n) if abs(fck - n * FATOR_KGF_TQS) < 1e-9 else 0.0


def fyk_kgf_tqs(fyk: float) -> float:
    """MPa: o fyk de categoria como o TQS o usa (CA-50 → 5000 kgf/cm² → 490,3 MPa)."""
    return _classe_em_kgf_tqs(fyk, 10.0)


def fck_da_classe(fck: float) -> float:
    """D-2431: o fck de classe (30 MPa) de um concreto convertido como o TQS (29,42 MPa); outro valor fica. Os relatórios
    mostram a classe, como o SELEC do TQS («fck (MPa) 30.0»), e as expressões da norma escritas para a classe (ηc, αc, λ,
    εc2, εcu, αv2, x/d) usam este valor; só o fcd leva o convertido (VI.11g7 e VI.11g8; D-2434)."""
    n = round(fck / FATOR_KGF_TQS)
    return float(n) if abs(fck - n * FATOR_KGF_TQS) < 1e-9 else fck


def fyk_da_categoria(fyk: float) -> float:
    """D-2431: o fyk de categoria (500 MPa) de um aço convertido como o TQS (490,3 MPa); outro valor fica. O η1 e a
    tabela de ancoragem (9.3.2.1) vão pela categoria, não pelo valor do cálculo."""
    n = round(fyk / (10.0 * FATOR_KGF_TQS))
    return n * 10.0 if abs(fyk - n * 10.0 * FATOR_KGF_TQS) < 1e-9 else fyk


@dataclass(frozen=True)
class ValorNormativo:
    nome: str
    valor: float
    unidade: str
    origem: str


def _origem(norma: str, item: str) -> str:
    if perfil_2014(norma):
        return f"NBR 6118:2014 {item}"
    return f"NBR 6118:2023 {item} (Emenda 1:2026 não altera)"


def modulo_tangente_inicial(fck: float, agregado: str = AGREGADO_PADRAO) -> float:
    """Eci (MPa), NBR 6118 8.2.8 (mesma expressão na 2014 e na 2023).

    fck ≤ 50 MPa: Eci = αE · 5600 · √fck
    fck > 50 MPa (2014: C55 a C90): Eci = 21,5·10³ · αE · (fck/10 + 1,25)^(1/3)
    """
    return eci(fck, ALFA_E[agregado])


def eci(fck: float, alfa_e: float = 1.0) -> float:
    """Eci (MPa) com αE numérico, NBR 6118 8.2.8: αE·5600·√fck (fck ≤ 50) ou 21,5·10³·αE·(fck/10 + 1,25)^(1/3).
    Ponto único para os motores portados que guardam o αE como número (revisão de otimização, item 5)."""
    if fck <= 50.0:
        return alfa_e * 5600.0 * math.sqrt(fck)
    return 21.5e3 * alfa_e * (fck / 10.0 + 1.25) ** (1.0 / 3.0)


def ecs(fck: float, alfa_e: float = 1.0) -> float:
    """Ecs = αi·Eci (MPa), NBR 6118 8.2.8, com αE numérico."""
    return alfa_i(fck) * eci(fck, alfa_e)


def alfa_i(fck: float) -> float:
    """αi = 0,8 + 0,2 · fck/80 ≤ 1,0 (NBR 6118 8.2.8, 2014 e 2023)."""
    return min(0.8 + 0.2 * fck / 80.0, 1.0)


def modulo_secante(fck: float, agregado: str = AGREGADO_PADRAO) -> float:
    """Ecs = αi · Eci (MPa), NBR 6118 8.2.8 (igual na 2014 e na 2023)."""
    return alfa_i(fck) * modulo_tangente_inicial(fck, agregado)


def resistencia_tracao_media(fck: float, norma: str) -> float:
    """fct,m (MPa), NBR 6118 8.2.5.

    fck ≤ 50 MPa (as duas edições): fct,m = 0,3 · fck^(2/3)
    acima de C50, NBR 6118:2014 (C55 a C90): fct,m = 2,12 · ln(1 + 0,11 · fck)
    acima de 50 MPa, NBR 6118:2023: fct,m = 2,12 · ln[1 + 0,1 · (fck + 8)]
    """
    if fck <= 50.0:
        return 0.3 * fck ** (2.0 / 3.0)
    if perfil_2014(norma):
        return 2.12 * math.log(1.0 + 0.11 * fck)
    return 2.12 * math.log(1.0 + 0.1 * (fck + 8.0))


def propriedades_concreto(fck: float, agregado: str, norma: str, modulo_usuario: float | None = None
                          ) -> list[ValorNormativo]:
    eci = modulo_tangente_inicial(fck, agregado)
    resultado = [
        ValorNormativo("fck", fck, "MPa", "usuário"),
        ValorNormativo("αE", ALFA_E[agregado], "", _origem(norma, "8.2.8") + f", agregado {agregado}"),
        ValorNormativo("Eci", eci, "MPa", _origem(norma, "8.2.8") + (
            "" if modulo_usuario is None else "; só referência, o cálculo usa o Ecs do usuário")),
    ]
    if modulo_usuario is None:
        resultado.append(ValorNormativo("Ecs", modulo_secante(fck, agregado), "MPa", _origem(norma, "8.2.8")))
    else:
        resultado.append(ValorNormativo("Ecs", modulo_usuario, "MPa", "usuário (substitui o valor da norma)"))
    fctm = resistencia_tracao_media(fck, norma)
    resultado += [
        ValorNormativo("fct,m", fctm, "MPa", _origem(norma, "8.2.5")),
        ValorNormativo("fctk,inf", 0.7 * fctm, "MPa", _origem(norma, "8.2.5")),
        ValorNormativo("fctk,sup", 1.3 * fctm, "MPa", _origem(norma, "8.2.5")),
    ]
    return resultado


def propriedades_aco_passivo(fyk: float, norma: str, modulo_usuario: float | None = None) -> list[ValorNormativo]:
    return [
        ValorNormativo("fyk", fyk, "MPa", "usuário"),
        ValorNormativo("Es", modulo_usuario if modulo_usuario is not None else ES_ACO_PASSIVO, "MPa",
                       "usuário (substitui o valor da norma)" if modulo_usuario is not None else _origem(norma, "8.3.5")),
    ]
