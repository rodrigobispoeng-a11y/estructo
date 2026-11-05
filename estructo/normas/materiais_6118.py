"""Propriedades de materiais pela NBR 6118 (concreto e aço passivo). Sem Qt.

Fórmulas conforme a NBR 6118:2014, item 8.2 (concreto) e 8.3 (aço). Para o perfil
NBR 6118:2023 + Emenda 2026 as mesmas fórmulas são usadas até a conferência dos itens alterados
(docs/DUVIDAS.md, D-01); a origem informa isso em cada valor.
Unidades: MPa e kN/m³.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

# NBR 6118:2014 8.2.8: αE pelo tipo de agregado graúdo
ALFA_E = {"basalto ou diabásio": 1.2, "granito ou gnaisse": 1.0, "calcário": 0.9, "arenito": 0.7}
AGREGADO_PADRAO = "granito ou gnaisse"

FCK_MINIMO, FCK_MAXIMO = 20.0, 90.0     # 8.2.1: classes C20 a C90 (NBR 8953, grupos I e II)
# Entre C50 e C55 a norma não define qual expressão usar (8.2.5 e 8.2.8 só cobrem até 50 e a
# partir de 55). Hipótese conservadora (DUVIDAS D-03): esse intervalo aberto é rejeitado.
FAIXA_INDEFINIDA = (50.0, 55.0)


def fck_em_faixa_indefinida(fck: float) -> bool:
    return FAIXA_INDEFINIDA[0] < fck < FAIXA_INDEFINIDA[1]
ES_ACO_PASSIVO = 210_000.0              # MPa, 8.3.5
PESO_ESPECIFICO_CONCRETO_ARMADO = 25.0  # kN/m³, 8.2.2
PESO_ESPECIFICO_ACO = 78.5              # kN/m³, 8.3.3 (massa específica 7850 kg/m³)
CATEGORIAS_ACO = {"CA-25": 250.0, "CA-50": 500.0, "CA-60": 600.0}   # fyk em MPa, NBR 7480 / 6118 8.3.1


@dataclass(frozen=True)
class ValorNormativo:
    nome: str
    valor: float
    unidade: str
    origem: str


def _origem(norma: str, item: str) -> str:
    if norma.startswith("NBR 6118:2014"):
        return f"NBR 6118:2014 {item}"
    return f"NBR 6118:2014 {item} (perfil {norma}: a conferir, DUVIDAS D-01)"


def modulo_tangente_inicial(fck: float, agregado: str = AGREGADO_PADRAO) -> float:
    """Eci (MPa), NBR 6118:2014 8.2.8.

    fck de 20 a 50 MPa: Eci = αE · 5600 · √fck
    fck de 55 a 90 MPa: Eci = 21,5·10³ · αE · (fck/10 + 1,25)^(1/3)
    """
    alfa_e = ALFA_E[agregado]
    if fck <= 50.0:
        return alfa_e * 5600.0 * math.sqrt(fck)
    return 21.5e3 * alfa_e * (fck / 10.0 + 1.25) ** (1.0 / 3.0)


def alfa_i(fck: float) -> float:
    """αi = 0,8 + 0,2 · fck/80 ≤ 1,0 (NBR 6118:2014 8.2.8)."""
    return min(0.8 + 0.2 * fck / 80.0, 1.0)


def modulo_secante(fck: float, agregado: str = AGREGADO_PADRAO) -> float:
    """Ecs = αi · Eci (MPa), NBR 6118:2014 8.2.8."""
    return alfa_i(fck) * modulo_tangente_inicial(fck, agregado)


def resistencia_tracao_media(fck: float) -> float:
    """fct,m (MPa), NBR 6118:2014 8.2.5.

    até C50: fct,m = 0,3 · fck^(2/3); de C55 a C90: fct,m = 2,12 · ln(1 + 0,11 · fck)
    """
    if fck <= 50.0:
        return 0.3 * fck ** (2.0 / 3.0)
    return 2.12 * math.log(1.0 + 0.11 * fck)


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
    fctm = resistencia_tracao_media(fck)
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
