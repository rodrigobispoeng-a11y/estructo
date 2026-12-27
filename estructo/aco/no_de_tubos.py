"""MET.29q: o tubo soldado em esquadro na face de um tubo quadrado ou retangular, pela NBR 16239:2013, 6.3 (nó T), a que a NBR 8800:2024 (6.1.14) manda. Sem Qt.

O 1,1 que multiplica as fórmulas da norma cancela o γa1. Medidas em mm, tensões em MPa, forças em kN e momentos em kN·m. O índice 0 é o do tubo que recebe e o 1, o do que
chega; `b`, no sentido da largura da face, e `h`, ao longo do tubo que recebe."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco import barras as ba
from estructo.aco.materiais import GAMA_A1, E
from estructo.aco.parede_do_tubo import FY_CHEIO, GAMA_N, MAIS_FINA
from estructo.aco.ligacoes import perna_minima

ITEM = "NBR 16239, Tab. 10 e 12"
FACE_CEDE = 0.85                                             # β até o qual a face governa


@dataclass(frozen=True)
class NoT:
    b0: float
    h0: float
    t0: float
    fy0: float
    b1: float
    h1: float
    t1: float
    fy1: float
    redondo: bool = False                                    # o que chega
    n: float = 0.0                                           # maior compressão no tubo que recebe ÷ fy

    @property
    def beta(self) -> float:
        return self.b1 / self.b0

    @property
    def kn(self) -> float:
        return max(0.0, min(1.0, 1.3 - 0.4 * self.n / min(self.beta, FACE_CEDE)))


def largura_eficaz(no: NoT) -> float:
    """bef das Tabelas 10 e 12: a parte da parede de través do tubo que chega em que a força passa."""
    return min(1.0, 10 * no.t0 / no.b0 * no.fy0 * no.t0 / (no.fy1 * no.t1)) * no.b1


def _plastico(no: NoT) -> tuple[float, float]:
    """mm³: Z do tubo que chega, sem o raio dos cantos, para o momento ao longo do tubo que recebe e o de lado."""
    b, h, bi, hi = no.b1, no.h1, no.b1 - 2 * no.t1, no.h1 - 2 * no.t1
    return (b * h * h - bi * hi * hi) / 4, (h * b * b - hi * bi * bi) / 4


def _da_face(no: NoT, beta: float) -> tuple[float, float, float]:
    """Modo A: as charneiras na face. (N, momento ao longo do tubo, momento de lado), sem o γa1."""
    base, eta, b1, livre = 1.1 * no.kn * no.fy0 * no.t0 ** 2, no.h1 / no.b0, beta * no.b0, 1 - beta
    return (base * (2 * eta + 4 * math.sqrt(livre)) / livre / 1e3, base * no.h1 * (1 / (2 * eta) + 2 / math.sqrt(livre) + eta / livre) / 1e6,
            base * (no.h1 * (1 + beta) / (2 * livre) + math.sqrt(2 * no.b0 * b1 * (1 + beta) / livre)) / 1e6)


def resistencias(no: NoT) -> tuple[float, float, float]:
    """(N, momento ao longo do tubo que recebe, momento de lado) de cálculo, o menor de todos os modos. Acima de β = 0,85: a força, da face às paredes de lado em linha reta
    (Tabela 10, nota b), com a flambagem delas, como se fosse sempre compressão; os momentos, também não mais que os da face com β = 0,85. No tubo redondo, π/4 das
    contas do quadrado de mesmo lado, que a Tabela 10 pede para a força e aqui vale também para os momentos."""
    beta, dura, bef = min(no.beta, 1.0), no.fy0 * no.t0, largura_eficaz(no)
    n, m, lado = _da_face(no, min(beta, FACE_CEDE))
    if beta > FACE_CEDE:
        chi = ba.fator_chi(3.46 * (no.h0 / no.t0 - 2) / (math.pi * math.sqrt(E / no.fy0)))
        paredes = chi * dura * (2.2 * no.h1 + 1.1 * no.t0) / 1e3
        n += (min(paredes, n) - n) * (beta - FACE_CEDE) / (1 - FACE_CEDE)
        n = min(n, no.fy1 * no.t1 * (2.2 * no.h1 - 4.4 * no.t1 + 2.2 * bef) / 1e3)
        if beta <= 1 - 2 * no.t0 / no.b0:
            n = min(n, 0.6 * dura * (2.2 * no.h1 + 2.2 * min(1.0, 10 * no.t0 / no.b0) * no.b1) / 1e3)
        z, zl = _plastico(no)
        m = min(m, 0.5 * dura * (1.1 * no.h1 + 5.5 * no.t0) ** 2 / 1e6, 1.1 * no.fy1 * (z - (no.b1 - bef) * no.h1 * no.t1) / 1e6)
        lado = min(lado, 1.1 * dura * (no.b0 - no.t0) * (no.h1 + 5 * no.t0) / 1e6, 1.1 * no.fy1 * (zl - 0.5 * (no.b1 - bef) ** 2 * no.t1) / 1e6)
    lado = min(lado, 2.2 * dura * (no.h1 * no.t0 + math.sqrt(no.b0 * no.h0 * no.t0 * (no.b0 + no.h0))) / 1e6)              # a seção que vira losango
    k = (math.pi / 4 if no.redondo else 1.0) / GAMA_A1 / (GAMA_N if max(no.fy0, no.fy1) > FY_CHEIO else 1.0)
    return k * n, k * m, k * lado


def fora_dos_limites(no: NoT) -> str:
    """O primeiro limite da Tabela 7 ou de 6.1.2 h) que o nó não atende; vazio, a norma vale. As paredes, como se o tubo que chega fosse comprimido."""
    n = lambda x, casas=2: f"{x:.{casas}f}".replace(".", ",")  # noqa: E731
    esbelta = lambda fy: min(36.0, 1.45 * math.sqrt(E / fy))  # noqa: E731
    quem = "o diâmetro" if no.redondo else "a largura"
    menor, maior = (0.4, 0.8) if no.redondo else (0.25, 1.0)
    if min(no.t0, no.t1) < MAIS_FINA - 1e-9:
        return f"a parede de {n(min(no.t0, no.t1))} mm é mais fina que os 2,5 mm da NBR 16239, 6.1.2"
    if not menor - 1e-9 <= no.beta <= maior + 1e-9:
        return f"{quem} do tubo que chega é {n(no.beta)} da face, fora de {n(menor)} a {n(maior)} (NBR 16239, Tabela 7)"
    if not 0.5 - 1e-9 <= no.h0 / no.b0 <= 2 + 1e-9 or not no.redondo and not 0.5 - 1e-9 <= no.h1 / no.b1 <= 2 + 1e-9:
        return "um lado do tubo tem mais que o dobro do outro (NBR 16239, Tabela 7)"
    if max(no.b0, no.h0) / no.t0 > esbelta(no.fy0) + 1e-9:
        return f"o lado do tubo que recebe tem {n(max(no.b0, no.h0) / no.t0, 1)} vezes a espessura, acima de {n(esbelta(no.fy0), 1)} (NBR 16239, Tabela 7)"
    limite = min(50.0, 0.05 * E / no.fy1) if no.redondo else min(35.0, esbelta(no.fy1))
    if max(no.b1, no.h1) / no.t1 > limite + 1e-9:
        return f"o lado do tubo que chega tem {n(max(no.b1, no.h1) / no.t1, 1)} vezes a espessura, acima de {n(limite, 1)} (NBR 16239, Tabela 7)"
    return ""


def perna_no_tubo(t0: float, t1: float) -> float:
    """mm, de 1 em 1: o filete do tubo de parede `t1` na face do de parede `t0` que conta inteiro (6.1.5.6) com aço de até 350 MPa e E70: garganta de 0,707·w a
    0,6·485/1,35 = 215,6 MPa contra 0,6·350/1,1 da parede que recebe ou 350/1,1 da que chega."""
    return max(perna_minima(min(t0, t1)), math.ceil(min(1.253 * t0, 2.088 * t1) - 1e-6))


def largura_da_solda(no: NoT, fluxo: float, chapa: bool = False) -> float:
    """mm: quanto de cada filete de través conta. O filete que resiste (`fluxo`, N/mm) ao menos tanto quanto a parede que recebe, na punção, ou a que chega conta inteiro (6.1.5.6);
    senão, bi,ef da Tabela A.3, até 4·t0, em esquadro. `chapa`: a de través, sem esse limite."""
    if fluxo >= min(0.6 * no.t0 * no.fy0 / GAMA_A1, no.fy1 * no.t1 / GAMA_A1):
        return no.b1
    return largura_eficaz(no) if chapa else min(largura_eficaz(no), 4 * no.t0)
