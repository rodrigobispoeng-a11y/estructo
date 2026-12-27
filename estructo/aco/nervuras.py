"""AS.6b (D-3665 a D-3667): a chapa xadrez com nervuras soldadas por baixo, de viga a viga.

A chapa vence só o espaço entre as nervuras, simplesmente apoiada nelas, e a nervura vence o vão entre as vigas com a faixa de chapa que trabalha
com ela. Tudo no começo do escoamento, W·fy/γa1 (NBR 8800:2024, 5.4.2), com a flecha até o limite das vigas de piso. A força concentrada se espalha no quadrado de 20 cm também ao longo do vão da chapa."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from estructo.aco import barras as ba
from estructo.aco import ligacoes as lg
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import E, GAMA_A1, GAMA_A2, Aco

QUADRADO = 0.20                          # m, o lado da área da força concentrada
PASSO_DA_SOLDA = 150.0                   # mm, de meio a meio dos trechos
TRECHO_MINIMO = 40.0                     # mm (6.2.6.2.3: também nunca menos de quatro pernas)
CADA = 10.0                              # mm, o arredondamento do trecho


@dataclass(frozen=True)
class Nervura:
    """A seção de uma nervura: barra chata em pé (`perfil` vazio) ou cantoneira com a ponta de uma aba na chapa. m."""
    h: float
    t: float
    perfil: str = ""
    aco: Aco | None = None                 # o da cantoneira, pelos critérios; a barra chata é do aço da chapa

    @property
    def area(self) -> float:
        return self.t * (2 * self.h - self.t) if self.perfil else self.t * self.h

    @property
    def largura(self) -> float:
        return self.h if self.perfil else self.t

    @property
    def centro(self) -> float:
        """Da face de baixo da chapa ao centro de gravidade."""
        if not self.perfil:
            return self.h / 2
        alma, aba = self.h * self.t, (self.h - self.t) * self.t
        return (alma * self.h / 2 + aba * (self.h - self.t / 2)) / (alma + aba)

    @property
    def inercia(self) -> float:
        i = self.t * self.h ** 3 / 12 + self.t * self.h * (self.h / 2 - self.centro) ** 2
        return i + ((self.h - self.t) * self.t ** 3 / 12 + (self.h - self.t) * self.t * (self.h - self.t / 2 - self.centro) ** 2 if self.perfil else 0.0)


@dataclass(frozen=True)
class Conjunta:
    """A nervura com a chapa: m⁴, m³; `y`, da face de cima da chapa à linha neutra; `s`, o momento estático da chapa, para a solda."""
    b: float
    i: float
    w: float
    y: float
    s: float


@lru_cache(maxsize=512)
def conjunta(n: Nervura, t: float, largura: float, vao: float, fy: float) -> Conjunta:
    """`largura`, a de chapa que cabe à nervura. Trabalham com ela até L/4 (L/8 de cada lado, como na mesa de concreto da viga mista) e até
    1,49·√(E/fy)·t, a largura que não flamba (o limite da Tabela 5 da NBR 8800:2024 para a parede presa nos dois lados)."""
    b = min(largura, vao / 4, 1.49 * math.sqrt(E / fy) * t)
    a = b * t
    y = (a * t / 2 + n.area * (t + n.centro)) / (a + n.area)
    i = b * t ** 3 / 12 + a * (y - t / 2) ** 2 + n.inercia + n.area * (t + n.centro - y) ** 2
    return Conjunta(b, i, i / max(y, t + n.h - y), y, a * (y - t / 2))


@dataclass(frozen=True)
class Trecho:
    """Um vão entre duas vigas, inteiro de `t0` a `t1`, com as posições das nervuras que o vencem e quanto elas param antes do eixo das vigas."""
    vao: float
    t0: float
    t1: float
    ts: tuple[float, ...]
    recuo: float
    entre: float = 1.0           # quanto a distribuída cresce pelos recortes (D-3662 e D-3744): na chapa entre as nervuras e na borda,
    meio: float = 1.0            # no momento e na flecha da nervura,
    ponta: float = 1.0           # no cortante dela
    junto: float = 1.0           # e na chapa junto da viga

    @property
    def espaco(self) -> float:
        return max((b - a for a, b in zip(self.ts, self.ts[1:])), default=0.0)

    @property
    def sobra(self) -> float:
        """O balanço da chapa, da última nervura à borda."""
        return max(self.ts[0] - self.t0, self.t1 - self.ts[-1])

    @property
    def quinhoes(self) -> list[float]:
        """A largura de piso que vai a cada nervura."""
        cortes = [self.t0, *((a + b) / 2 for a, b in zip(self.ts, self.ts[1:])), self.t1]
        return [b - a for a, b in zip(cortes, cortes[1:])]

    @property
    def quinhao(self) -> float:
        return max(self.quinhoes)


@dataclass(frozen=True)
class Carga:
    """kN/m² e kN, sem a carga a mais pelos recortes, que está no `Trecho`: de cálculo e de serviço."""
    fixa_d: float
    movel_d: float
    servico: float
    concentrada_d: float


def solda(n: Nervura, t: float) -> tuple[float, float]:
    """(perna, trecho) do filete, dos dois lados, em mm: a perna mínima e o trecho mínimo."""
    perna = lg.perna_minima(1000 * min(t, n.t))
    return perna, max(TRECHO_MINIMO, CADA * math.ceil(4 * perna / CADA - 1e-9))


def metal_base(n: Nervura, t: float, trecho: float, chapa: Aco) -> tuple[float, float]:
    """(kN, fy) que um trecho de solda (mm) passa por cisalhamento: a parede da nervura entre os dois filetes ou a chapa dos dois lados dela, no
    escoamento, 0,6·fy·Ag/γa1, ou na ruptura, 0,6·fu·Anv/γa2 (NBR 8800:2024, 6.5.5)."""
    def rd(aco: Aco, area: float) -> float:
        return 0.6 * min(aco.fy / GAMA_A1, aco.fu / GAMA_A2) * area / 1e3
    da_nervura = n.aco or chapa
    return min((rd(da_nervura, trecho * 1000 * n.t), da_nervura.fy), (rd(chapa, 2 * trecho * 1000 * t), chapa.fy))


def casos(x: Trecho, n: Nervura, t: float, aco: Aco, q: Carga, limite: float) -> list[Verificacao]:
    """As verificações de um trecho com nervuras; `aco`, o da chapa; `limite`, o divisor da flecha."""
    saida, L, total, fy = [], x.vao, q.fixa_d + q.movel_d, aco.fy
    a_mais = lambda vezes: (ba.Passo("carga a mais pelo recorte", vezes, "vez"),) if vezes > 1.001 else ()
    wp, eip = t ** 2 / 6, E * 1000 * t ** 3 / 12
    rd = wp * fy * 1000 / GAMA_A1

    def chapa(nome: str, md: float, comb: str, *passos) -> None:
        saida.append(Verificacao(nome, md, rd, "kN·m/m", md / rd, comb, "Escoamento", None, "5.4.2", (*passos, ba.Passo("W por metro", wp * 1e6, "cm³/m"))))

    def flecha(nome: str, d: float, maxima: float, comb: str, *passos) -> None:
        saida.append(Verificacao(nome, 1000 * d, 1000 * maxima, "mm", d / maxima, comb, "", None, "Tabela B.1", passos))
    if (e := x.espaco) > 1e-6:
        passo = ba.Passo("entre nervuras", e, "m")
        chapa("Flexão da chapa entre as nervuras", x.entre * total * e ** 2 / 8, "Distribuída", passo, *a_mais(x.entre))
        if q.concentrada_d:
            # a força no quadrado de 20 cm, espalhada também no sentido deste vão
            braco = e / 4 - QUADRADO / 8 if e > QUADRADO else e ** 2 / 8 / QUADRADO
            chapa("Flexão da chapa entre as nervuras", x.entre * q.fixa_d * e ** 2 / 8 + q.concentrada_d * braco / QUADRADO, "Concentrada", passo, *a_mais(x.entre))
        flecha("Flecha da chapa entre as nervuras", 5 * x.entre * q.servico * e ** 4 / 384 / eip, e / limite, "Distribuída", passo, *a_mais(x.entre))
    if (c := x.sobra) > 1e-6:
        passo = ba.Passo("da nervura à borda", c, "m")
        chapa("Flexão da borda da chapa", x.entre * total * c ** 2 / 2, "Distribuída", passo, *a_mais(x.entre))
        if q.concentrada_d:
            braco = c - QUADRADO / 2 if c > QUADRADO else c ** 2 / 2 / QUADRADO
            chapa("Flexão da borda da chapa", x.entre * q.fixa_d * c ** 2 / 2 + q.concentrada_d * braco / QUADRADO, "Concentrada", passo, *a_mais(x.entre))
        flecha("Flecha da borda da chapa", x.entre * q.servico * c ** 3 * (4 * x.espaco + 3 * c) / 24 / eip, 2 * c / limite, "Distribuída", passo, *a_mais(x.entre))
    if (r := x.recuo) > 1e-6:                                             # entre o eixo da viga e a ponta da nervura a chapa vai sozinha
        passo = ba.Passo("da viga à ponta da nervura", r, "m")
        chapa("Flexão da chapa junto da viga", x.junto * total * r * (L - r) / 2, "Distribuída", passo, *a_mais(x.junto))
        if q.concentrada_d:
            chapa("Flexão da chapa junto da viga", x.junto * q.fixa_d * r * (L - r) / 2 + q.concentrada_d * r * (L - r) / L / min(QUADRADO, x.t1 - x.t0),
                  "Concentrada", passo, *a_mais(x.junto))
    b = x.quinhao
    s, fyn = conjunta(n, t, b, L, fy), min(fy, (n.aco or aco).fy)         # o começo do escoamento, no aço mais fraco dos dois
    rn, passos = s.w * fyn * 1000 / GAMA_A1, (ba.Passo("vão", L, "m"), ba.Passo("piso na nervura", b, "m"), ba.Passo("chapa que trabalha com ela", s.b, "m"),
                                             ba.Passo("I", s.i * 1e8, "cm⁴"), ba.Passo("W", s.w * 1e6, "cm³"), ba.Passo("fy", fyn, "MPa"), *a_mais(x.meio))
    momentos = {"Distribuída": x.meio * total * b * L ** 2 / 8, "Concentrada": x.meio * q.fixa_d * b * L ** 2 / 8 + q.concentrada_d * L / 4}
    for comb, md in momentos.items():
        saida.append(Verificacao("Flexão da nervura", 100 * md, 100 * rn, "kN·cm", md / rn, comb, "Escoamento", L / 2, "5.4.2", passos))
    flecha("Flecha da nervura", 5 * x.meio * q.servico * b * L ** 4 / 384 / (E * 1000 * s.i), L / limite, "Distribuída", *passos[:4], *a_mais(x.meio))
    perna, trecho = solda(n, t)
    v = max(x.ponta * total * b * L / 2, x.ponta * q.fixa_d * b * L / 2 + q.concentrada_d)
    f = v * s.s / s.i * PASSO_DA_SOLDA / 1000                             # kN em cada passo
    r = lg.filete(f, 2 * trecho, perna / math.sqrt(2), 0.0, lg.ELETRODOS["E70"])
    base, fyb = metal_base(n, t, trecho, aco)
    rd, modo, item = min((r.rd, "Metal da solda", r.item), (base, "Metal-base", "6.5.5"))
    saida.append(Verificacao("Solda da nervura", f, rd, "kN", f / rd, "", modo, None, item,
                             (ba.Passo("V", v, "kN"), ba.Passo("perna", perna, "mm"), ba.Passo("trecho", trecho, "mm"), ba.Passo("a cada", PASSO_DA_SOLDA, "mm"),
                              *a_mais(x.ponta), *([ba.Passo("fy", fyb, "MPa")] if modo == "Metal-base" else []))))
    return saida
