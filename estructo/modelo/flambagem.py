"""Comprimentos de flambagem e travamento das mesas digitados na peça de aço (MET.35d, pedido do Eng. Rodrigo de 27/12/2026, como no CYPE 3D). Sem Qt.

A barra, a viga e cada lance do pilar guardam em `flambagem` só o que foi digitado (metros). O que não está ali fica no automático, que sai das
peças que travam (`aco.verificacao_edificio`). As regras estão na D-4311.
"""
from __future__ import annotations

import math

KLX, KLY, KLZ, CIMA, BAIXO = CAMPOS = ("klx", "kly", "klz", "lb_cima", "lb_baixo")
ROTULOS = {KLX: "KLx", KLY: "KLy", KLZ: "KLz", CIMA: "Lb da mesa de cima", BAIXO: "Lb da mesa de baixo"}
EM_PE = ("Pilar", "Montante de fechamento")   # nestas não há mesa de cima: o nome é o do lado do y da seção
MINIMO, MAXIMO = 0.01, 200.0                 # m; o Lb pode ser zero, a mesa travada em todo o comprimento


def rotulos(em_pe: bool = False) -> dict[str, str]:
    return {**ROTULOS, CIMA: "Lb da mesa do lado +y", BAIXO: "Lb da mesa do lado −y"} if em_pe else ROTULOS


def minimo(campo: str) -> float:
    return 0.0 if campo in (CIMA, BAIXO) else MINIMO


def defeito(valores) -> str:
    """O que está errado nos valores digitados, ou vazio."""
    if not isinstance(valores, dict):
        return "comprimentos de flambagem inválidos."
    for campo, v in valores.items():
        if campo not in CAMPOS:
            return f"comprimento de flambagem desconhecido ({campo})."
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not minimo(campo) <= v <= MAXIMO:
            return f"{ROTULOS[campo]} deve ficar entre {'0' if minimo(campo) == 0 else '0,01'} e 200 m."
    return ""


def com(valores: dict, campo: str, v: float | None) -> dict:
    """Outro dicionário, com o campo digitado ou, com `v` None, de volta ao automático."""
    novo = {k: x for k, x in valores.items() if k != campo}
    return novo if v is None else {**novo, campo: float(v)}


def juntos(listas, automatico: dict | None = None) -> dict:
    """O de uma peça feita de várias: o maior dos digitados. Onde só algumas têm valor, ele não fica menor que o `automatico`; sem este, sai."""
    saida = {}
    for c in CAMPOS:
        digitados = [x[c] for x in listas if c in x]
        if digitados and len(digitados) == len(listas):
            saida[c] = max(digitados)
        elif digitados and automatico is not None:
            saida[c] = max(*digitados, automatico[c])
    return saida
