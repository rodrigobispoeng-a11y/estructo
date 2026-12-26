"""SE.1: o perfil do solo de cada furo e a escolha dos furos que valem num ponto da planta. Sem Qt.

Cinco critérios: a média das duas sondagens mais próximas (padrão), a de todas, as duas com peso pelo inverso da distância; a
média simples de todas; só a mais próxima; ou um furo escolhido. Cada fundação pode ter o seu (SE.7b, `da_fundacao`). A média é a do coeficiente calculado em cada furo, não a do
NSPT, porque as camadas de dois furos não se correspondem (D-2790). A mola vertical da estaca, que não é linear nele, usa o perfil médio das
grandezas do solo (`fonte.Fonte`, com os `pesos` daqui).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.estacas.calculadora import CamadaSolo

DUAS, TODAS, SIMPLES, PROXIMA, ESCOLHIDA = "duas", "todas", "simples", "proxima", "escolhida"
CRITERIOS = {DUAS: "média ponderada das duas mais próximas", TODAS: "média ponderada de todas",
             SIMPLES: "média simples de todas", PROXIMA: "a mais próxima", ESCOLHIDA: "uma sondagem escolhida"}
NO_FURO = 0.01                          # m: ponto sobre o furo, vale só ele


@dataclass(frozen=True)
class Perfil:
    """Um furo: camadas e NSPT em profundidade (m) a partir da boca; `x`, `y` em planta (m)."""
    nome: str
    camadas: tuple[CamadaSolo, ...]
    spt: tuple[tuple[float, float], ...]          # (profundidade, NSPT)
    x: float = 0.0
    y: float = 0.0
    cota_boca: float = 0.0
    nivel_agua: float | None = None
    id: str = ""                                  # da sondagem no modelo

    def profundidade(self, cota: float) -> float:
        """Profundidade (m) no furo de uma cota absoluta; negativa acima da boca (o cálculo recusa)."""
        return self.cota_boca - cota


def do_edificio(edificio) -> list[Perfil]:
    """Os furos lançados no edifício que têm camadas classificadas e NSPT."""
    from estructo.modelo.sondagens import cota_da_boca
    from estructo.fundacoes.interacao import tabelas
    saida = []
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sondagens", ()) or ():
            camadas = tuple(tabelas.camada(float(c.topo), float(c.base), c.tipo, c.linhas) for c in s.camadas if c.tipo)
            spt = tuple((float(z), float(n)) for z, n in s.nspt if n is not None)
            if camadas and spt:
                saida.append(Perfil(s.nome, camadas, spt, s.x, s.y, cota_da_boca(s, pav.cota), s.nivel_agua, s.id))
    return saida


def da_fundacao(elemento, padrao: str) -> tuple[str, str]:
    """(critério, id do furo escolhido) da fundação (`sondagem` do bloco, da sapata, do tubulão ou da estaca do radier); `padrao`: o do edifício."""
    s = getattr(elemento, "sondagem", "")
    return (s or padrao, "") if not s or s in CRITERIOS else (ESCOLHIDA, s)


def pesos(perfis, ponto, criterio: str = DUAS, nome: str = "") -> list[tuple[Perfil, float]]:
    """Os furos que valem no ponto (x, y) com os pesos, de soma 1. ValueError sem sondagem ou sem a escolhida."""
    if criterio not in CRITERIOS:
        raise ValueError(f"Critério de sondagem desconhecido: {criterio}.")
    furos = sorted(((math.dist(ponto, (p.x, p.y)), p) for p in perfis), key=lambda t: (t[0], t[1].nome))
    if not furos:
        raise ValueError("Sem sondagem para calcular as molas do solo.")
    if criterio == ESCOLHIDA:
        achado = next((p for _d, p in furos if nome and nome in (p.id, p.nome)), None)
        if achado is None:
            raise ValueError("A sondagem escolhida não existe mais no edifício ou está sem camadas classificadas e NSPT.")
        return [(achado, 1.0)]
    if criterio == PROXIMA:
        return [(furos[0][1], 1.0)]
    if criterio == SIMPLES:
        return [(p, 1.0 / len(furos)) for _d, p in furos]
    if furos[0][0] < NO_FURO:
        return [(furos[0][1], 1.0)]
    if criterio == DUAS:
        furos = furos[:2]
    soma = sum(1.0 / d for d, _p in furos)
    return [(p, 1.0 / d / soma) for d, p in furos]


def media(perfis, ponto, calculo, criterio: str = DUAS, nome: str = "") -> float:
    """`calculo(perfil)` nos furos que valem no ponto, com os pesos do critério."""
    return sum(w * calculo(p) for p, w in pesos(perfis, ponto, criterio, nome))
