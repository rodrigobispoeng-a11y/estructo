"""MET.29m: a parede do tubo que recebe uma chapa soldada ao longo dele, com o tubo como banzo ou pilar. Sem Qt.

A NBR 8800:2024 (6.1.14) deixa as ligações com perfil tubular para norma própria. Aqui (D-3522) valem as resistências da EN 1993-1-8 para chapa
longitudinal: Tabela 7.3 no tubo redondo e 7.13 no retangular, as mesmas do CIDECT, com o γa1 da NBR 8800 no lugar do γM5, que é menor.
Medidas em mm, tensões em MPa, forças em kN e momentos em kN·m."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import GAMA_A1, GAMA_A2

MAIS_GROSSO = "Espessura máxima da parede do tubo"
FLEXAO, PUNCAO = "Flexão da parede do tubo", "Punção da parede do tubo"
ESBELTEZ, PROPORCAO, CHAPA_GROSSA = "Espessura mínima da parede do tubo", "Lado maior do tubo em relação ao menor", "Espessura da chapa em relação à face do tubo"
TAB_REDONDO, TAB_RETANGULAR = "EN 1993-1-8, Tab. 7.3", "EN 1993-1-8, Tab. 7.13"
FY_CHEIO = 355.0                         # MPa: acima dele a EN reduz as resistências (7.1.1)
MAIS_LONGA = 4.0                         # a chapa além de 4 diâmetros não soma resistência no redondo


@dataclass(frozen=True)
class Parede:
    redondo: bool
    largura: float                       # da face que recebe a chapa, ou o diâmetro
    altura: float                        # o outro lado
    t: float
    fy: float
    fu: float
    chapa: float                         # espessura da chapa
    comprimento: float                   # soldado
    uso: float = 0.0                     # maior compressão no tubo junto do nó, em parte da que faz a parede escoar


def fator_da_compressao(redondo: bool, uso: float) -> float:
    """kp (redondo) e km (retangular): quanto a compressão que já corre no tubo tira da parede. Tração não tira. O tubo todo comprimido no escoamento deixa 1 %,
    para o aproveitamento continuar um número."""
    n = max(0.0, uso)
    return max(0.01, min(1.0, 1 - 0.3 * n * (1 + n) if redondo else 1.3 * (1 - n)))


def _aco_de_alta(p: Parede) -> float:
    return 0.9 if p.fy > FY_CHEIO else 1.0


def forca_resistente(p: Parede) -> float:
    """kN, perpendicular à parede, com a chapa carregada no centro."""
    k = fator_da_compressao(p.redondo, p.uso) * _aco_de_alta(p) * p.fy * p.t ** 2 / GAMA_A1 / 1e3
    if p.redondo:
        return 5 * k * (1 + 0.25 * min(p.comprimento / p.largura, MAIS_LONGA))
    return k * (2 * p.comprimento / p.largura + 4 * math.sqrt(max(0.0, 1 - p.chapa / p.largura)))


def verificar(p: Parede, n: float, v: float, m: float) -> list[Conferencia]:
    """`n` perpendicular à parede e `v` ao longo do tubo, no centro do trecho soldado, com o momento `m` no plano da chapa. O momento resistente é
    0,5·h1·N1,Rd, e N e M somam em linha: juntos equivalem à força |N| + 2·|M|/h1."""
    n, v, m, h = abs(n), abs(v), abs(m), p.comprimento
    rd = forca_resistente(p)
    fluxo = math.hypot(n / h + 6e3 * m / h ** 2, v / h)                                          # kN/mm, na ponta mais carregada da chapa
    corta = _aco_de_alta(p) * 2 * p.t * 0.6 * min(p.fy / GAMA_A1, p.fu / GAMA_A2) / 1e3
    esforcos = Passo("N", n, "kN"), Passo("M", m, "kN·m")
    return [Conferencia(FLEXAO, TAB_REDONDO if p.redondo else TAB_RETANGULAR, n + 2e3 * m / h, rd, passos=(
                *esforcos, Passo("M1,Rd", rd * h / 2e3, "kN·m"), Passo("h1", h, "mm"), Passo("t0", p.t, "mm"),
                Passo("kp" if p.redondo else "km", fator_da_compressao(p.redondo, p.uso)), Passo("fy", p.fy, "MPa"))),
            Conferencia(PUNCAO, "6.5.5", fluxo, corta, "kN/mm", passos=(
                *esforcos, Passo("V", v, "kN"), Passo("h1", h, "mm"), Passo("t0", p.t, "mm"), Passo("fy", p.fy, "MPa"), Passo("fu", p.fu, "MPa")))]


def disposicoes(p: Parede) -> list[Conferencia]:
    """Os limites em que as resistências valem. O tubo comprimido tem de ser também de classe 2 (EN 1993-1-1, Tab. 5.2)."""
    item = TAB_REDONDO if p.redondo else TAB_RETANGULAR
    maior, menor = max(p.largura, p.altura), min(p.largura, p.altura)
    tabela, esbeltez = ("EN 1993-1-8, Tab. 7.1", 50.0) if p.redondo else ("EN 1993-1-8, Tab. 7.8", 35.0)
    if p.uso > 0:
        esbeltez = min(esbeltez, 70 * 235 / p.fy if p.redondo else 38 * math.sqrt(235 / p.fy) + 3)
    r = [Conferencia(ESBELTEZ, tabela, p.t, maior / esbeltez, "mm", False)]
    if p.redondo:
        r.append(Conferencia(MAIS_GROSSO, tabela, p.t, p.largura / 10, "mm"))
    else:
        r += [Conferencia(PROPORCAO, "EN 1993-1-8, Tab. 7.8", maior, 2 * menor, "mm"), Conferencia(CHAPA_GROSSA, item, p.chapa, 0.2 * p.largura, "mm")]
    return r
