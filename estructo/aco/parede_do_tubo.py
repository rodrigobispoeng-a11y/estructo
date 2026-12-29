"""MET.29m e MET.29p: a parede do tubo que recebe uma chapa soldada ao longo dele, com o tubo como banzo ou pilar. Sem Qt.

A NBR 8800:2024 (6.1.14) manda as ligações com perfil tubular para a NBR 16239:2013. Aqui (D-3522) valem as resistências dela para chapa longitudinal (6.5):
Tabela 21 no tubo redondo e 22 no retangular. O 1,1 que multiplica as fórmulas dela cancela o γa1, como na norma.
Medidas em mm, tensões em MPa, forças em kN e momentos em kN·m."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco.barras import Passo
from estructo.aco.ligacoes import GAMA_W2, Conferencia
from estructo.aco.materiais import GAMA_A1, GAMA_A2, E

MAIS_GROSSO = "Espessura máxima da parede do tubo"
FLEXAO, PUNCAO = "Flexão da parede do tubo", "Punção da parede do tubo"
ESBELTEZ, PROPORCAO, CHAPA_GROSSA = "Espessura mínima da parede do tubo", "Lado maior do tubo em relação ao menor", "Espessura da chapa em relação à face do tubo"
RASGADO_FINO = "Espessura mínima da parede do tubo rasgado"
TAB_REDONDO, TAB_RETANGULAR = "NBR 16239, Tab. 21", "NBR 16239, Tab. 22"
FY_CHEIO, GAMA_N = 350.0, 1.1            # 6.1.2 g): acima de 350 MPa, as resistências se dividem ainda por γn
MAIS_FINA = 2.5                          # mm, 6.1.2 h): do tubo em que se solda, que é o da seção 6; a barra rasgada é da 5.1
MAIS_LONGA = 4.0                         # Tabela 21, η ≤ 4: a chapa além de 4 diâmetros não soma resistência no redondo
RASGADO = 45.0                           # 5.1.2: d/t do redondo e h/t do retangular rasgado na chapa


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
    uso: float = 0.0                     # maior compressão no tubo junto do nó ÷ fy/γa1
    passante: bool = False               # a chapa atravessa o tubo e se solda nas duas paredes


def fator_da_compressao(redondo: bool, uso: float) -> float:
    """kp (redondo) e km (retangular), 6.1.3.3: quanto a compressão que já corre no tubo tira da parede; n é a tensão de cálculo ÷ fy, sem o γa1. Tração não tira."""
    n = max(0.0, uso) / GAMA_A1
    return max(0.01, min(1.0, 1 - 0.3 * n * (1 + n) if redondo else 1.3 * (1 - n)))


def _aco_de_alta(p: Parede) -> float:
    return 1 / GAMA_N if p.fy > FY_CHEIO else 1.0


def forca_resistente(p: Parede) -> float:
    """kN, perpendicular à parede, com a chapa carregada no centro."""
    k = 1.1 * fator_da_compressao(p.redondo, p.uso) * _aco_de_alta(p) * p.fy * p.t ** 2 / GAMA_A1 / 1e3
    if p.redondo:
        return 5 * k * (1 + 0.25 * _comprimento_que_vale(p) / p.largura)
    livre = 1 - p.chapa / p.largura
    k *= 2 if p.passante else 1                                  # a Tabela 21 não traz a passante: no redondo fica a chapa de um lado só, a menor (D-4355)
    return k / max(livre, 0.01) * (2 * p.comprimento / p.largura + 4 * math.sqrt(max(0.0, livre)))


def momento_resistente(p: Parede) -> float:
    """kN·m, no plano da chapa."""
    return (0.8 if p.redondo else 0.5) * _comprimento_que_vale(p) * forca_resistente(p) / 1e3


def _comprimento_que_vale(p: Parede) -> float:
    return min(p.comprimento, MAIS_LONGA * p.largura) if p.redondo else p.comprimento


def forca_equivalente(p: Parede, n: float, m: float) -> float:
    """kN: a força sozinha que aproveita a parede tanto quanto `n` e `m` juntos. 6.5.2.2: N/NRd + (M/MRd)^k ≤ 1, com k = 1 no retangular e 2 no redondo. O
    aproveitamento é o inverso do número pelo qual N e M se multiplicam até a soma dar 1."""
    a, b = abs(n), abs(m) * forca_resistente(p) / momento_resistente(p)
    return (a + math.sqrt(a * a + 4 * b * b)) / 2 if p.redondo else a + b


def verificar(p: Parede, n: float, v: float, m: float) -> list[Conferencia]:
    """`n` perpendicular à parede e `v` ao longo do tubo, no centro do trecho soldado, com o momento `m` no plano da chapa. O corte da parede junto da solda é o da
    NBR 8800, 6.5.5, com N, M e V: mais severo que o modo D da Tabela 21, que só tem N e M, e pedido também no retangular."""
    n, v, m, h = abs(n), abs(v), abs(m), p.comprimento
    fluxo = math.hypot(n / h + 6e3 * m / h ** 2, v / h)                                          # kN/mm, na ponta mais carregada da chapa
    corta = _aco_de_alta(p) * 2 * p.t * 0.6 * min(p.fy / GAMA_A1, p.fu / GAMA_A2) / 1e3
    esforcos = Passo("N", n, "kN"), Passo("M", m, "kN·m")
    return [Conferencia(FLEXAO, TAB_REDONDO if p.redondo else TAB_RETANGULAR, forca_equivalente(p, n, m), forca_resistente(p), passos=(
                *esforcos, Passo("Mip,ch,Rd", momento_resistente(p), "kN·m"), Passo("hch" if p.redondo else "bch", h, "mm"), Passo("t0", p.t, "mm"),
                Passo("kp" if p.redondo else "km", fator_da_compressao(p.redondo, p.uso)), Passo("fy", p.fy, "MPa"))),
            Conferencia(PUNCAO, "6.5.5", fluxo, corta, "kN/mm", passos=(
                *esforcos, Passo("V", v, "kN"), Passo("h1", h, "mm"), Passo("t0", p.t, "mm"), Passo("fy", p.fy, "MPa"), Passo("fu", p.fu, "MPa")))]


def disposicoes(p: Parede) -> list[Conferencia]:
    """Os limites em que as resistências valem: 6.2.1 b) no redondo e 6.5.1.2 no retangular, que tem de ser compacto. Compacto: NBR 8800, 5.1.2.1 e D.2.7, com o
    limite da mesa nas quatro paredes, porque o tubo pode estar todo comprimido, e a parte plana de 5.1.2.2.3 d), o lado menos 4·t."""
    maior, menor = max(p.largura, p.altura), min(p.largura, p.altura)
    if p.redondo:
        return [Conferencia(ESBELTEZ, "NBR 16239, 6.2.1", p.t, max(p.largura / 50, MAIS_FINA), "mm", False),
                Conferencia(MAIS_GROSSO, "NBR 16239, 6.2.1", p.t, p.largura / 10, "mm")]
    minima = max(p.largura / 30, p.altura / 35, maior / (1.12 * math.sqrt(E / p.fy) + 4), MAIS_FINA)
    return [Conferencia(ESBELTEZ, "NBR 16239, 6.5.1.2", p.t, minima, "mm", False), Conferencia(PROPORCAO, "NBR 16239, Tab. 7", maior, 2 * menor, "mm"),
            Conferencia(CHAPA_GROSSA, TAB_RETANGULAR, p.chapa, 0.2 * p.largura, "mm")]


def do_rasgado(lado: float, t: float) -> Conferencia:
    """A ponta de tubo rasgada na chapa: `lado` é o diâmetro ou, no retangular, a altura perpendicular à chapa."""
    return Conferencia(RASGADO_FINO, "NBR 16239, 5.1.2", t, lado / RASGADO, "mm", False)


def perna_ductil(t: float, fy: float, fw: float) -> float:
    """mm inteiros: a perna dos filetes dos dois lados que resistem, por metro, à própria chapa de espessura `t` (6.1.5.6 b), para a solda não romper antes dela."""
    return float(math.ceil(t * fy / GAMA_A1 * GAMA_W2 / (2 * 0.6 * fw * math.sqrt(0.5)) - 1e-6))
