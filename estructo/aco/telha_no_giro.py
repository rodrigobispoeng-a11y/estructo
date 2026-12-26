"""AS.9r: a telha parafusada como trava ao giro da terça do beiral (D-3903). Sem Qt; kN e m.

A telha é uma mola de giro ao longo da terça, com a rigidez do parafuso e da chapa em volta dele: EN 1993-1-3:2006, 10.1.5.2(5) e Tabela 10.3. A NBR 14762 não dá essa
rigidez, só a resistência do parafuso (10.5.3). O momento que a telha segura vira tração no parafuso, com o braço até a borda da mesa, e soma-se à sucção do vento."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import barras as ba
from estructo.aco.materiais import Aco
from estructo.aco.secoes import SecaoAco
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

NOME = "Parafusos da telha"
C100 = {1: 2.6, 2: 1.7}                     # kN·m/m por rad na mesa de 100 mm, pela distância entre parafusos em ondas: na sucção, os menores da Tabela 10.3
VALE_LIVRE = 0.040                          # m: onda baixa mais larga que isto cede mais (bT,max)
ONDA = 0.185                                # m: bR
ARRUELA = 0.016 - 1e-9                      # m: a menor da tabela, que é a da folha de telhamento
D_PARAFUSO, CABECA, ARRUELA_MINIMA = 0.0055, 0.00794, 0.00127     # m: 12-14; o sextavado de 5/16" entre faces; a espessura mínima de 10.5
FU_DA_TELHA, GAMA = 310.0, 2.0              # MPa: ZAR 230, o aço mais fraco das telhas; 10.5
BRACO_MINIMO = 0.025                        # m: do parafuso à borda da mesa, 10.1.5.2(7)
MESA_MAXIMA = 0.200                         # m: até onde vai a fórmula de kba


@dataclass(frozen=True)
class Telha:
    """A fixação de uma telha trapezoidal na terça."""
    rigidez_100: float                      # kN·m/m por rad, na mesa de 100 mm
    por_parafuso: float                     # m de terça que cada parafuso leva
    e: float                                # m, da chapa


@dataclass(frozen=True)
class NaTerca:
    """A telha numa seção de terça."""
    mola: float                             # kN·m/m por rad
    braco: float                            # m
    por_parafuso: float
    rd: float                               # kN por parafuso
    modo: str


def nota(giro: float) -> str:
    """`giro`: rad, com a calha cheia, sem majorar."""
    return (f"A telha segura parte do giro que a calha dá à terça (critério do edifício), e com a calha cheia sobra um giro de {math.degrees(giro):.1f}°, que inclina a calha junto. "
            "Confira os parafusos, a arruela de 16 mm e a espessura da telha.").replace(".", ",", 1)


def rigidez(salto: int, passo: float, vale: float, e: float) -> float:
    """CD,A na mesa de 100 mm (eq. 10.17): `salto`, de quantas em quantas ondas há parafuso; `passo` da onda, largura do `vale` e espessura, em m."""
    kt = (1000 * e / 0.75) ** (1.5 if e < 0.75e-3 else 1.1)
    return C100[salto] * kt * min(1.0, ONDA / passo) * min(1.0, math.sqrt(VALE_LIVRE / vale))


def da_macro(v: dict) -> tuple[Telha | None, str]:
    """(a telha dos parâmetros da macro, "") ou (None, por que ela não conta)."""
    produto, variante = pr.do_painel(v)
    if produto.linha != pr.TELHA or not produto.crista:
        return None, "só a telha trapezoidal de aço, de uma chapa, tem a rigidez na norma"
    if fc.tem_luz(v):
        return None, "há telha translúcida entre as de aço, e ela não tem a rigidez na norma"
    ondas = max(1, round(produto.util / produto.passo))
    com = pr.nas_ondas(ondas)
    salto = max(b - a for a, b in zip(com, [*com[1:], com[0] + ondas]))           # a vizinha continua a contagem
    if salto not in C100:
        return None, "os parafusos ficam a mais de duas ondas um do outro"
    passo = produto.util / ondas
    return Telha(rigidez(salto, passo, passo - produto.crista - 2 * produto.rampa, variante.e), salto * passo, variante.e), ""


def na_terca(telha: Telha, s: SecaoAco, aco: Aco) -> NaTerca | None:
    """None quando a mesa é estreita demais para o parafuso, ou mais larga que o limite da rigidez. No I o parafuso fica no meio de meia mesa."""
    braco = s.b / 4 if s.forma == "I" else s.b / 2
    if braco < BRACO_MINIMO - 1e-9 or s.b >= MESA_MAXIMA:
        return None
    kba = (s.b / 0.100) ** 2 if s.b < 0.125 else 1.25 * s.b / 0.100
    arranca = 0.85 * s.tf * D_PARAFUSO * aco.fu * 1e3 / GAMA                       # 10.5.3.1
    dwe = min(CABECA + 2 * ARRUELA_MINIMA + telha.e, ARRUELA)
    rasga = 1.5 * telha.e * dwe * FU_DA_TELHA * 1e3 / GAMA                         # 10.5.3.2
    return NaTerca(telha.rigidez_100 * kba, braco, telha.por_parafuso, min(arranca, rasga),
                   "Arrancamento do parafuso da terça" if arranca < rasga else "Rasgamento da telha em volta do parafuso")


def nos_parafusos(t: NaTerca, momento: np.ndarray, succao: np.ndarray):
    """(tração sobre a resistente, passos de um deles), por combinação × estação. `momento`: o que a telha segura, kN·m/m; `succao`: a carga para cima na terça, kN/m."""
    forca = t.por_parafuso * (momento / t.braco + succao)

    def passos(c: int, k: int) -> tuple[ba.Passo, ...]:
        return (ba.Passo("CD,A da telha", t.mola, "kN·m/m/rad", "EN 1993-1-3, 10.1.5.2"), ba.Passo("momento na telha", float(momento[c, k]), "kN·m/m", "D-3903"),
                ba.Passo("braço do parafuso", 1000 * t.braco, "mm"), ba.Passo("sucção na terça", float(succao[c, k]), "kN/m"), ba.Passo("terça por parafuso", t.por_parafuso, "m"))
    return forca, passos
