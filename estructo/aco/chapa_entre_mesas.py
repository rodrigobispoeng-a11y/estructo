"""MET.9q: a chapa do suporte da longarina no pilar I de lado para a parede (D-3775). Sem Qt.

A face aberta do pilar não tem mesa onde soldar. A chapa entra entre as duas mesas até a alma e é soldada nas duas, em cima e embaixo; a solda na
alma existe e fica a favor da segurança. As mesas recebem a força no plano delas, e não se dobram. O que a chapa traz na borda das mesas (o peso, que a
dobra, e o vento, no plano dela) vai para as duas linhas de solda.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.modelo import perfis_metalicos as pf

FOLGA = 0.001                    # m, de cada lado, para a chapa entrar entre as mesas
CHANFRO = 0.020                  # m, nos cantos junto da alma: o raio do laminado
MENOR = 0.040                    # m de solda em cada mesa


@dataclass(frozen=True)
class EntreMesas:
    largura: float               # m, da chapa entre as mesas
    profundidade: float          # m, da borda das mesas à alma

    @property
    def solda(self) -> float:
        """m de cordão em cada mesa, de cada lado da chapa."""
        return self.profundidade - CHANFRO


def do_perfil(nome: str) -> EntreMesas | None:
    """None quando o perfil não é I de mesas iguais ou é estreito demais."""
    p = pf.perfil(nome)
    e = EntreMesas((p.h - 2 * p.tf) / 1000 - 2 * FOLGA, (p.b - p.tw) / 2000)
    return e if p.forma == "I" and not p.mesas and e.solda >= MENOR and e.largura > 2 * CHANFRO + 0.01 else None


def na_solda(e: EntreMesas, mx, my, p, vt, va) -> np.ndarray:
    """kN/m no ponto mais solicitado dos quatro cordões. Esforços na borda das mesas: `p` para dentro do pilar, `vt` fora do plano da chapa, `va` de mesa a
    mesa, `mx` que dobra a chapa e `my` no plano dela."""
    c, n = e.solda, 4 * e.solda
    fora = np.abs(mx) + np.abs(vt) * c / 2                                       # no meio dos cordões
    no_plano = np.abs(my) + np.abs(va) * c / 2
    polar = 4 * (c ** 3 / 12 + c * (e.largura / 2) ** 2)
    z = np.abs(vt) / n + fora * (c / 2) / (4 * c ** 3 / 12)
    y = np.abs(p) / n + no_plano * (e.largura / 2) / polar
    x = np.abs(va) / n + no_plano * (c / 2) / polar
    return np.sqrt(x ** 2 + y ** 2 + z ** 2)


def na_chapa(e: EntreMesas, espessura: float, fy: float, mx, vt) -> tuple[np.ndarray, float, float]:
    """(fração usada, Trd, Mrd) da faixa entre as mesas, plástica e sem o γ: ela leva a cada mesa metade do momento por torção e a força por flexão, apoiada
    nas soldas. `fy` em kPa, já dividido pelo γ."""
    c = e.solda
    trd = 0.6 * fy * espessura ** 2 / 2 * (c - espessura / 3)
    mrd = fy * c * espessura ** 2 / 4
    torcao = (np.abs(mx) + np.abs(vt) * c / 2) / 2
    return torcao / trd + np.abs(vt) * e.largura / 4 / mrd, trd, mrd


def contorno(e: EntreMesas, largura: float, pe: float, topo: float) -> list[tuple[float, float]]:
    """mm, na vista da chapa: `pe` é a borda das mesas e `topo` a ponta da chapa; `largura` a de fora do pilar."""
    a, b, fundo, q = 500 * e.largura, largura / 2, pe - 1000 * e.profundidade, 1000 * CHANFRO
    if math.isclose(a, b, abs_tol=0.5):
        a = b - 0.5
    return [(-a + q, fundo), (a - q, fundo), (a, fundo + q), (a, pe), (b, pe), (b, topo), (-b, topo), (-b, pe), (-a, pe), (-a, fundo + q)]
