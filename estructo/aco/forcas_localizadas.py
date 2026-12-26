"""MET.25d e MET.25f: mesa e alma de perfil I ou H sob força transversal localizada, sem enrijecedor (NBR 8800:2024, 5.7). Sem Qt.

A força atua na face de fora da mesa, perpendicular a ela e centrada na alma, como a que a mesa da viga leva ao pilar. O que passa da menor
resistência é o que os enrijecedores e as soldas deles recebem (5.7.9.1 a 5.7.9.3). Aqui também o painel de alma entre as mesas da viga (5.7.7) e
as medidas mínimas do enrijecedor (5.7.9.5). Medidas em m, resistências em kN."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco import ligacoes as lig
from estructo.aco.barras import SEM_ENRIJECEDOR, Passo, altura_plana, cortante_y
from estructo.aco.materiais import GAMA_A1, Aco, E
from estructo.aco.secoes import SecaoAco

KN = 1000.0                                  # de MN para kN: MPa × m²


@dataclass(frozen=True)
class Limite:
    """Um estado-limite e a resistência de cálculo dele, kN."""
    nome: str
    item: str
    rd: float


def flexao_da_mesa(s: SecaoAco, aco: Aco, ponta: float) -> Limite:
    """5.7.2, só na tração. `ponta`: distância da força à extremidade da barra."""
    rd = 6.25 * s.tf ** 2 * aco.fy / GAMA_A1 * KN
    return Limite("flexão local da mesa", "5.7.2", rd / 2 if ponta < 10 * s.tf else rd)


def escoamento_da_alma(s: SecaoAco, aco: Aco, ln: float, ponta: float) -> Limite:
    """5.7.3. `ln`: comprimento de atuação da força ao longo da barra. No perfil soldado, `raio` é zero: a perna do filete entre a mesa e a alma
    não é dado do catálogo, e sem ela k fica menor, a favor da segurança."""
    k = s.tf + s.raio
    return Limite("escoamento local da alma", "5.7.3", 1.10 * ((5.0 if ponta > s.h else 2.5) * k + ln) * aco.fy * s.tw / GAMA_A1 * KN)


def enrugamento_da_alma(s: SecaoAco, aco: Aco, ln: float, ponta: float) -> Limite:
    """5.7.4, só na compressão."""
    longe, r = ponta >= s.h / 2, ln / s.h
    parcela = 3 * r if longe or r <= 0.2 else 4 * r - 0.2
    rd = (0.66 if longe else 0.33) * s.tw ** 2 / GAMA_A1 * (1 + parcela * (s.tw / s.tf) ** 1.5) * math.sqrt(E * aco.fy * s.tf / s.tw)
    return Limite("enrugamento da alma", "5.7.4", rd * KN)


def flambagem_lateral_da_alma(s: SecaoAco, destravado: float) -> Limite | None:
    """5.7.5, na compressão com a rotação da mesa carregada impedida; None se ela não pode ocorrer. `destravado`: o maior comprimento sem
    contenção lateral que passa pela seção da força. Cr = 16E, o do momento acima do início do escoamento, que é o menor."""
    h = altura_plana(s)
    r = (h / s.tw) / (destravado / s.b)
    if r > 2.30:
        return None
    return Limite("flambagem lateral da alma", "5.7.5", 16 * E * s.tw ** 3 * s.tf / (GAMA_A1 * h ** 2) * (0.94 + 0.37 * r ** 3) * KN)


def instabilidade_da_alma(s: SecaoAco, aco: Aco, ponta: float) -> Limite:
    """5.7.6: duas forças de compressão, uma em cada mesa, na mesma seção."""
    rd = 24 * s.tw ** 3 * math.sqrt(E * aco.fy) / (GAMA_A1 * altura_plana(s)) * KN
    return Limite("instabilidade da alma por compressão", "5.7.6", rd / 2 if ponta < s.h / 2 else rd)


def na_tracao(s: SecaoAco, aco: Aco, ln: float, ponta: float) -> Limite:
    """O menor dos estados-limite da força que puxa a mesa."""
    return min(flexao_da_mesa(s, aco, ponta), escoamento_da_alma(s, aco, ln, ponta), key=lambda x: x.rd)


def na_compressao(s: SecaoAco, aco: Aco, ln: float, ponta: float, destravado: float, par: bool = False) -> Limite:
    """O menor dos estados-limite da força que empurra a mesa. `par`: a outra mesa também é empurrada na mesma seção."""
    todos = [escoamento_da_alma(s, aco, ln, ponta), enrugamento_da_alma(s, aco, ln, ponta), flambagem_lateral_da_alma(s, destravado)]
    if par:
        todos.append(instabilidade_da_alma(s, aco, ponta))
    return min((x for x in todos if x is not None), key=lambda x: x.rd)


def cisalhamento_do_painel(s: SecaoAco, aco: Aco, fsd: float, nsd: float, enrijecedores: float = SEM_ENRIJECEDOR) -> lig.Conferencia:
    """5.7.7.1. `fsd`: o cortante no painel, com o do pilar; `nsd`: a compressão no pilar, kN; `enrijecedores`: m, a distância entre os que fecham o painel."""
    v, npl = cortante_y(s, aco, enrijecedores), s.area * aco.fy * KN
    r = nsd / npl
    fator = 1.0 if r <= 0.4 else max(1.4 - r, 0.0)
    return lig.Conferencia("Cisalhamento do painel de alma", "5.7.7", abs(fsd), fator * v.rd, "kN", passos=(
        *v.passos, Passo("VRd", v.rd, "kN", "5.4.3.1"), Passo("NSd", nsd, "kN"), Passo("Npl", npl, "kN", "5.7.7.1"), Passo("Redução pela normal", fator, "", "5.7.7.1")))


def enrijecedor_do_painel(b: float, t: float, s: SecaoAco, aco: Aco, a: float) -> bool:
    """5.4.3.1.3-b e -c: se o par de enrijecedores de largura `b` e espessura `t` serve para contar a distância `a` entre eles em kv."""
    h = altura_plana(s)
    j = max(2.5 / (a / h) ** 2 - 2.0, 0.5)
    return b / t <= 0.56 * math.sqrt(E / aco.fy) and t * (2 * b + s.tw) ** 3 / 12 >= a * s.tw ** 3 * j


def medidas_do_enrijecedor(b: float, t: float, s: SecaoAco, bf: float, tf: float) -> tuple[lig.Conferencia, lig.Conferencia]:
    """5.7.9.5: (largura, espessura), mm. `bf` e `tf`: da mesa que traz a força; vale a maior entre ela e a do pilar, a que recebe (D-3416)."""
    return (lig.Conferencia("Largura mínima do enrijecedor", "5.7.9.5-a", 1000 * b, 1000 * (max(s.b, bf) / 3 - s.tw / 2), "mm", False),
            lig.Conferencia("Espessura mínima do enrijecedor", "5.7.9.5-b", 1000 * t, 1000 * max(s.tf / 2, tf / 2, b / 16), "mm", False))
