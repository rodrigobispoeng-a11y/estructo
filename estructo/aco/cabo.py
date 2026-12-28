"""MET.39c: a resistência do tirante de cabo de aço e dos terminais dele. Só tração. Sem Qt.

A NBR 8800:2024 não dá a resistência do cabo; vale a EN 1993-1-11, 6.2: FRd é o menor de Fuk/(1,5·γR) e Fk/γR, com Fuk = ke·Fmin. Num cabo de
pernas a parcela de Fk nunca governa contra o laço com grampos (D-4304)."""
from __future__ import annotations

from estructo.aco import barras as ba
from estructo.aco.materiais import Aco
from estructo.modelo import cabos
from estructo.modelo import perfis_metalicos as pf

GAMA_R = 1.0                     # sem medidas contra a flexão do cabo na ancoragem (EN 1993-1-11, Tabela 6.2)
DA_RUPTURA = 1.5
DA_CARGA_DE_TRABALHO = 1.5       # a conversão da carga de trabalho das peças forjadas para a resistência de cálculo (D-3355)
CABO, ESTICADOR, MANILHA = "Ruptura do cabo no laço com grampos", "Resistência do esticador", "Resistência da manilha"


def tracao(perfil: str, aco: Aco) -> ba.Resistencia:
    d = pf.do_cabo(perfil)
    fmin = cabos.ruptura(d, aco.fu)
    rd = cabos.KE_DO_GRAMPO * fmin / (DA_RUPTURA * GAMA_R)
    return ba.Resistencia(rd, CABO, ((CABO, rd),), (
        ba.Passo("Fmin", fmin, "kN", "ISO 2408"), ba.Passo("ke", cabos.KE_DO_GRAMPO, "", "EN 1993-1-11, Tabela 6.3"), ba.Passo("γR", GAMA_R, "", "EN 1993-1-11, Tabela 6.2")))


def _da_peca(modo: str, carga: float) -> ba.Resistencia:
    rd = DA_CARGA_DE_TRABALHO * carga
    return ba.Resistencia(rd, modo, ((modo, rd),), (ba.Passo("Carga de trabalho", carga, "kN"), ba.Passo("Conversão para a resistência de cálculo", DA_CARGA_DE_TRABALHO)))


def terminais(perfil: str) -> dict[str, ba.Resistencia]:
    t = cabos.TERMINAIS[pf.do_cabo(perfil)]
    return {"Esticador": _da_peca(ESTICADOR, t.esticador.carga), "Manilha": _da_peca(MANILHA, t.manilha.carga)}


def resistencia(perfil: str, aco: Aco) -> ba.Resistencia:
    """A do tirante montado: o cabo ou o terminal mais fraco."""
    return min((tracao(perfil, aco), *terminais(perfil).values()), key=lambda r: r.rd)
