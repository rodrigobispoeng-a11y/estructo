"""Contrato de esforços do pilar e arranque para as fundações (U.9; D-234, D-204, D-226). Sem Qt; kN, m, graus.

Convenção global (a mesma do contrato dos blocos, `estructo.fundacoes.blocos.contrato`): esforços que o trecho de
cima do pilar transmite ao de baixo na seção (na base do primeiro lance, as ações do pilar no topo da fundação), nos
eixos globais x, y (planta) e z (para cima):
- N > 0 é compressão; Vx e Vy são forças em +x e +y;
- Mx, My e T são as componentes do vetor momento pela regra da mão direita em torno de +x, +y e +z.
Assim My > 0 comprime o lado +x e Mx > 0 comprime o lado −y da seção.

Núcleo de seção (U.2): plano ε = ε0 + φx·v + φy·u nos eixos locais (u, v) da seção, compressão positiva, com
Mx_núcleo = ∫σ·v e My_núcleo = ∫σ·u (Mx_núcleo > 0 comprime +v). A seção local está girada de `rotacao` (graus,
anti-horário) em relação aos eixos globais e o seu ponto (0, 0) fica em (x, y) globais. Passagem (teste de sinal):
    Mu = c·Mx + s·My,  Mv = −s·Mx + c·My   (componentes do vetor momento nos eixos locais, c = cos θ, s = sen θ)
    Mx_núcleo = −Mu,   My_núcleo = +Mv
(a força de compressão σ·dA aplicada para baixo em (u, v) tem momento (−σ·v, +σ·u) em torno de (u, v)).

Arranque (combinado com a frente de blocos, Q.5d3): id igual ao do `PilarNoBloco`, barras na posição global, força
em cada barra por combinação de ELU com o mesmo nome da combinação (tração negativa, kN), cota da base do pilar. A
força vem do plano de deformação de equilíbrio da seção com os esforços de cálculo da base (diagrama de ELU, 17.2.2)
e é a do aço (As·σs). lb,nec fica com os blocos (9.4).

Referência: o (x, y) do `PilarEntrada` é a origem da seção local (o centroide) e os esforços estão nesse ponto; se o
ponto de referência do `PilarNoBloco` for outro, o transporte (M += N·e) e a translação para o sistema local do bloco
ficam com o Q.5d3. As barras saem em coordenadas globais do edifício. O plano de deformação, os esforços e o gancho
no `ArranquePilar` ficam para o U.9b/c e o U.10; o momento mínimo na base do arranque, para o U.10b (as seções do lance do U.9c já verificam a
envoltória mínima).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

ESTACOES = ("base", "topo", "intermediaria")
ESTADOS = ("ELU", "ELS-QP", "ELS-FREQ", "CARACTERISTICO")
ORIGENS = ("digitado", "TQS", "Estructo")


@dataclass(frozen=True)
class EsforcoPilar:
    """Esforços simultâneos numa estação do lance para uma combinação (convenção global do cabeçalho)."""
    pilar: str
    lance: str
    estacao: str
    cota: float                    # m, cota absoluta da estação
    combinacao: str                # id estável da combinação
    estado_limite: str = "ELU"
    origem: str = "digitado"
    N: float = 0.0
    Vx: float = 0.0
    Vy: float = 0.0
    Mx: float = 0.0
    My: float = 0.0
    T: float = 0.0

    def __post_init__(self):
        if self.estacao not in ESTACOES:
            raise ValueError(f"estação desconhecida: {self.estacao}")
        if self.estado_limite not in ESTADOS:
            raise ValueError(f"estado-limite desconhecido: {self.estado_limite}")
        if self.origem not in ORIGENS:
            raise ValueError(f"origem desconhecida: {self.origem}")

    def no_nucleo(self, rotacao: float) -> tuple[float, float, float]:
        """(N, Mx_núcleo, My_núcleo) nos eixos locais da seção girada de `rotacao` graus (ver o cabeçalho)."""
        c, s = math.cos(math.radians(rotacao)), math.sin(math.radians(rotacao))
        mu = c * self.Mx + s * self.My
        mv = -s * self.Mx + c * self.My
        return self.N, -mu, mv


@dataclass(frozen=True)
class LancePilar:
    id: str
    comprimento: float             # m, de piso a piso
    cota_base: float               # m
    le_x: float                    # m, comprimento equivalente para o momento Mx do núcleo (altura em v)
    le_y: float                    # m, para My do núcleo (altura em u)
    secao: object                  # SecaoConcreto nos eixos locais (u, v), origem no centroide
    mola_base: float = 0.0         # kN·m/rad (método geral, U.7c1)
    mola_topo: float = 0.0


@dataclass(frozen=True)
class PilarEntrada:
    """Entrada do motor de pilares: posição, rotação e lances (de baixo para cima), esforços e efeitos já cobertos
    pela análise (por exemplo {"global"} quando o γz ou o P-Δ vieram do pórtico, 15.7)."""
    id: str
    x: float
    y: float
    rotacao: float
    lances: tuple[LancePilar, ...]
    esforcos: tuple[EsforcoPilar, ...] = ()
    efeitos_cobertos: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self):
        if not self.lances:
            raise ValueError(f"{self.id}: pilar sem lances")
        ids = {la.id for la in self.lances}
        for e in self.esforcos:
            if e.pilar != self.id or e.lance not in ids:
                raise ValueError(f"{self.id}: esforço de outro pilar ou lance ({e.pilar}, {e.lance})")

    def esforcos_base(self, estado_limite: str = "ELU") -> list[EsforcoPilar]:
        """Esforços na base do primeiro lance (os que vão para a fundação)."""
        l0 = self.lances[0].id
        return [e for e in self.esforcos if e.lance == l0 and e.estacao == "base" and e.estado_limite == estado_limite]


@dataclass(frozen=True)
class BarraArranque:
    x: float                       # m, global
    y: float
    bitola_mm: float
    fyk: float                     # MPa


@dataclass(frozen=True)
class ArranquePilar:
    pilar: str                     # mesmo id do `PilarNoBloco`
    cota_base: float               # m
    barras: tuple[BarraArranque, ...]
    forcas: dict                   # combinação → tupla de forças por barra (kN, tração negativa), na ordem de `barras`

    def tracionadas(self, combinacao: str) -> list[int]:
        return [i for i, f in enumerate(self.forcas[combinacao]) if f < 0.0]


class SemEquilibrioNaBase(ValueError):
    """Os esforços de cálculo da base passam da capacidade da seção (sem plano de equilíbrio no ELU)."""


def forcas_nas_barras(secao, n: float, mx: float, my: float) -> tuple[float, ...]:
    """Força no aço de cada barra (As·σs, kN, compressão positiva) no plano de equilíbrio do ELU (17.2.2) para os
    esforços do núcleo; recusa fora da capacidade ou além dos limites de deformação."""
    from estructo.concreto.secao.equilibrio import equilibrio
    from estructo.concreto.secao.materiais import DIAGRAMA_ELU
    from estructo.concreto.secao.momento_curvatura import _excesso

    elu = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ELU, fluencia=0.0))
    r = equilibrio(elu, n, mx, my)
    if not r.convergiu:
        raise SemEquilibrioNaBase("sem plano de equilíbrio para os esforços da base")
    if _excesso(elu, r.plano) > 1e-9:
        raise SemEquilibrioNaBase("os esforços da base passam dos limites de deformação do ELU (17.2.2)")
    p = r.plano
    return tuple(float(b.area * b.aco.tensao(p.em(b.x, b.y))) for b in elu.barras)


def arranque(pilar: PilarEntrada) -> ArranquePilar:
    """Arranque do 1º lance para a fundação: barras da seção da base em posição global e, para cada combinação de
    ELU na base, a força em cada barra (tração negativa)."""
    la = pilar.lances[0]
    c, s = math.cos(math.radians(pilar.rotacao)), math.sin(math.radians(pilar.rotacao))
    barras = tuple(BarraArranque(pilar.x + c * b.x - s * b.y, pilar.y + s * b.x + c * b.y, b.bitola_mm, b.aco.fyk)
                   for b in la.secao.barras)
    forcas = {}
    for e in pilar.esforcos_base("ELU"):
        if e.combinacao in forcas:
            raise ValueError(f"{pilar.id}: combinação repetida na base: {e.combinacao}")
        forcas[e.combinacao] = forcas_nas_barras(la.secao, *e.no_nucleo(pilar.rotacao))
    return ArranquePilar(pilar.id, la.cota_base, barras, forcas)
