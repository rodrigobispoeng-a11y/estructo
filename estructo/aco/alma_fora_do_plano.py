"""MET.25n: a alma do pilar empurrada ou puxada por uma mesa soldada nela de través, e o enrijecedor por trás que leva essa força às mesas do pilar (D-4002). Sem Qt.

A NBR 8800:2024 não dá esta conta: a 5.7 trata da força nas mesas. A alma é uma placa comprida entre as duas mesas do pilar, e a resistência dela sai das linhas de
plastificação (Johansen), as mesmas da parede do tubo retangular com chapa de través (NBR 16239; CIDECT, guia 3), aqui com os lados só apoiados nas mesas.
Medidas em m, forças em kN."""
from __future__ import annotations

import math

from estructo.aco.barras import Passo
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import GAMA_A1, Aco, E

PLASTIFICACAO = "Linhas de plastificação"   # no lugar do item da norma, que não dá esta conta
KN = 1000.0                                  # de MN para kN: MPa × m²
OPOSTA, IGUAL, PONTA = "oposta", "igual", "ponta"         # o que há ao lado da faixa: uma força contrária, uma no mesmo sentido ou a ponta do pilar

Vizinhos = tuple[tuple[str, float], ...]     # (o que é, m): de um lado da faixa


def flexao_da_alma(vao: float, tw: float, b: float, c: float, fy: float, acima: Vizinhos = (), abaixo: Vizinhos = (), engastada: bool = False) -> float:
    """kN de cálculo da faixa rígida `b` × `c` (na largura e na altura do pilar) no meio da alma de largura `vao`. `acima` e `abaixo`: o que há de cada lado dela. A
    distância às outras forças é de meio a meio das faixas; à ponta do pilar, da borda da faixa.

    Com a = (vao − b)/2 e as linhas a x da faixa, o trabalho por unidade de deslocamento, em mp = fy·tw²/4, é (1 + k)·(c + x₁ + x₂)·2/a + 2·vao/x₁ + 2·vao/x₂,
    com k = 1 no lado engastado e 0 no apoiado; o menor sai em x = √(vao·a/(1 + k))."""
    a, k = (vao - min(b, vao)) / 2, 2.0 if engastada else 1.0
    if a < 1e-6:
        return math.inf                              # de mesa a mesa não há placa para dobrar: vale `puncao_da_alma`
    x = math.sqrt(vao * a / k)

    def lado(vizinhos: Vizinhos) -> float:
        menor = 2 * k * x / a + 2 * vao / x
        for qual, d in vizinhos:
            if qual == PONTA:                        # a alma desce inteira com a faixa
                menor = min(menor, 2 * k * d / a)
            elif qual == OPOSTA:                     # a placa entre as duas gira em bloco, com o meio parado: sem a linha de lá
                menor = min(menor, k * d / a + 2 * vao / d)
            else:                                    # as duas descem juntas, e a placa entre elas também
                menor = min(menor, k * d / a)
        return menor
    return (2 * k * c / a + lado(acima) + lado(abaixo)) * fy * tw ** 2 / 4 / GAMA_A1 * KN


def largura_efetiva(vao: float, tw: float, b: float, fy: float | None = None, t: float = 0.0, fy_mesa: float = 1.0) -> float:
    """m, da mesa de largura `b` que leva a força para a alma, mais flexível no meio (CIDECT, guia 3, chapa de través no tubo): 10·tw/b₀·b na punção e, com a mesa de
    espessura `t`, vezes fy·tw/(fy_mesa·t) nela e na solda. b₀ é a largura de fora do tubo de mesma parede."""
    b = min(b, vao)
    return min(10 * tw / (vao + 2 * tw) * (1.0 if fy is None else fy * tw / (fy_mesa * t)) * b, b)


def puncao_da_alma(vao: float, tw: float, b: float, c: float, fy: float) -> float:
    """kN de cálculo ao corte da alma no contorno da faixa, com as bordas de través na largura efetiva."""
    return 0.6 * fy / GAMA_A1 * tw * (2 * c + 2 * largura_efetiva(vao, tw, b)) * KN


def conferir_a_alma(forca: float, vao: float, tw: float, b: float, c: float, aco: Aco, acima: Vizinhos, abaixo: Vizinhos) -> list[Conferencia]:
    P = abs(forca)
    dela = (Passo("Força da mesa na alma", P, "kN"), Passo("Vão da alma entre as mesas", 1000 * vao, "mm"), Passo("tw", 1000 * tw, "mm"),
            Passo("Largura da mesa", 1000 * b, "mm"), Passo("fy", aco.fy, "MPa"))
    puncao = Conferencia("Alma do pilar, à punção da mesa", "6.5.5", P, puncao_da_alma(vao, tw, b, c, aco.fy), "kN",
                         passos=(*dela, Passo("Largura efetiva da mesa", 1000 * largura_efetiva(vao, tw, b), "mm")))
    if math.isinf(rd := flexao_da_alma(vao, tw, b, c, aco.fy, acima, abaixo)):
        return [puncao]
    perto = [d for lado in (acima, abaixo) for qual, d in lado if qual != PONTA]
    if perto:
        dela = (*dela, Passo("Até a outra mesa mais perto", 1000 * min(perto), "mm"))
    return [Conferencia("Alma do pilar, à flexão entre as mesas dele", PLASTIFICACAO, P, rd, "kN", passos=dela), puncao]


def esbelto(largura: float, t: float, aco: Aco) -> bool:
    """A borda livre do enrijecedor pode flambar antes de escoar (NBR 8800, anexo da flambagem local, elementos apoiados numa borda)."""
    return largura / t > 0.56 * math.sqrt(E / aco.fy)


def conferir_o_enrijecedor(forca: float, vao: float, b: float, largura: float, junto_da_mesa: float, t: float, aco: Aco, fora: float = 0.0) -> list[Conferencia]:
    """A chapa por trás da alma como uma viga entre as mesas do pilar, sozinha, com a força espalhada na largura `b` da mesa que chega. `largura`: da alma à borda dela, na
    menor seção; `junto_da_mesa`: o que encosta em cada mesa do pilar; `fora`: do meio da mesa que chega ao da alma, que muda a reação e pouco o momento, a favor da segurança."""
    P = abs(forca)
    momento, w = P * (2 * vao - min(b, vao)) / 8, t * largura ** 2 / 6
    dela = Passo("Força da mesa na alma", P, "kN"), Passo("Vão entre as mesas do pilar", 1000 * vao, "mm"), Passo("t", 1000 * t, "mm")
    return [Conferencia("Enrijecedor atrás da alma, à flexão", "5.4.2", momento, w * aco.fy / GAMA_A1 * KN, "kN·m",
                        passos=(*dela, Passo("Largura da chapa", 1000 * largura, "mm"), Passo("W", w * 1e6, "cm³"), Passo("fy", aco.fy, "MPa"))),
            Conferencia("Enrijecedor atrás da alma, ao corte", "6.5.5", P * min(0.5 + fora / vao, 1.0), 0.6 * aco.fy / GAMA_A1 * t * junto_da_mesa * KN, "kN",
                        passos=(*dela, Passo("Encosto na mesa do pilar", 1000 * junto_da_mesa, "mm"), Passo("fy", aco.fy, "MPa")))]
