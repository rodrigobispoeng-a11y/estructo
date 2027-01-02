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
ficam com o Q.5d3. As barras saem em coordenadas globais do edifício. Por combinação, `zonas` dá o plano de
deformação, a linha neutra, a zona comprimida e a resultante do concreto em eixos globais (D-244, para o bloco repartir
a compressão); o gancho fica para o U.10; o momento mínimo na base do arranque, para o U.10b (as seções do lance do U.9c já verificam a
envoltória mínima).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.normas import materiais_6118 as pm6118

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
    # S.6 (combinado com a frente de pilares): 2ª ordem global já incluída nos esforços (horizontais da combinação
    # × fator_global: 1 em nós fixos, 0,95·γz até 1,3, 15.7.2) e o γz usado; False = não incluída (padrão)
    segunda_ordem_global: bool = False
    gama_z: float | None = None
    # PRE.10: (comprimento, ℓe,x, ℓe,y), em m, do lance em que a combinação age, quando não é o do modelo (na etapa de montagem um nível
    # ainda sem viga alonga o lance); ℓe nos eixos da seção, como no `LancePilar`
    do_lance: tuple[float, float, float] | None = None
    # D-3510: N da combinação quase permanente na mesma estação (Nsg da 15.8.4, fluência dos lances com λ > 90);
    # None = não informado (vale a hipótese da D-229, Nd/1,4)
    n_qp: float | None = None
    # U.11d2: os `EsforcoLamina` simultâneos das lâminas do pilar «Discretizado» ou das faixas do Modelo VI (U.11d3), cuja
    # resultante no centroide são os esforços acima; None = barra única. Quem muda os esforços sem refazer as lâminas põe None
    laminas: tuple | None = None
    # U.11d5 (D-4640): só na estação "topo" do lance com nó interno ou de lances unidos (D-1360): os trechos entre nós, de baixo para
    # cima, cada um (`laminas` na base dele, `laminas` no topo dele). No nó as lâminas se ligam, e o diagrama delas salta: o topo de
    # um trecho não é a base do seguinte. Só vale com `laminas`; None = um trecho só, ou lance sem os esforços por lâmina inteiros
    trechos: tuple | None = None

    def __post_init__(self):
        if self.estacao not in ESTACOES:
            raise ValueError(f"estação desconhecida: {self.estacao}")
        if self.estado_limite not in ESTADOS:
            raise ValueError(f"estado-limite desconhecido: {self.estado_limite}")
        if self.origem not in ORIGENS:
            raise ValueError(f"origem desconhecida: {self.origem}")
        if self.segunda_ordem_global and self.gama_z is None:
            raise ValueError("2ª ordem global incluída sem o γz usado")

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

    def da_combinacao(self, medidas: tuple[float, float, float] | None) -> "LancePilar":
        """PRE.10: o lance com as medidas de `EsforcoPilar.do_lance`."""
        return self if medidas is None else replace(self, comprimento=medidas[0], le_x=medidas[1], le_y=medidas[2])


@dataclass(frozen=True)
class EsforcoLamina:
    """Esforços de uma lâmina (`laminas.LaminaPilar`) numa estação do lance, para uma combinação (U.11d, D-232; pórtico
    com o pilar "Discretizado"). Eixos da lâmina: 1 do (u0, v0) para o (u1, v1), 2 o 1 girado de +90°, z para cima;
    a mesma regra do cabeçalho com (1, 2, z) no lugar de (x, y, z):
    - N > 0 é compressão; V_plano e V_fora são forças em +1 e +2;
    - M_plano é a componente do vetor momento em torno de +2 (flexão no plano da lâmina): > 0 comprime a ponta
      (u1, v1); M_fora, em torno de +1 (flexão fora do plano): > 0 comprime a face −2; T em torno de +z."""
    pilar: str
    lance: str
    lamina: str
    estacao: str
    cota: float
    combinacao: str
    estado_limite: str = "ELU"
    origem: str = "Estructo"
    N: float = 0.0
    V_plano: float = 0.0
    V_fora: float = 0.0
    M_plano: float = 0.0
    M_fora: float = 0.0
    T: float = 0.0
    n_qp: float | None = None      # N quase permanente da lâmina na estação, como no `EsforcoPilar` (D-3511)
    # U.11d3 (D-4532): (x, y, dx, dy, w, t) em m da faixa do pórtico com as lajes (D-2930): o centro dela a partir do centroide
    # das faixas (o da seção) e a direção 1, nos eixos globais, a largura e a espessura; None = lâmina do «Discretizado» (U.11d)
    faixa: tuple | None = None

    def __post_init__(self):
        if self.estacao not in ESTACOES:
            raise ValueError(f"estação desconhecida: {self.estacao}")
        if self.estado_limite not in ESTADOS:
            raise ValueError(f"estado-limite desconhecido: {self.estado_limite}")
        if self.origem not in ORIGENS:
            raise ValueError(f"origem desconhecida: {self.origem}")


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
class ConcretoArranque:
    """Parâmetros do diagrama parábola-retângulo de ELU usado no plano da base (8.2.10.1 e 17.2.2), para o bloco
    integrar a tensão em sub-regiões da zona comprimida (D-244). σc = αc·fcd·[1 − (1 − ε/εc2)^n] até εc2 e αc·fcd
    depois, com αc = 0,85·ηc; zero na tração."""
    fck: float                     # MPa
    gama_c: float
    alfa_c: float                  # 0,85·ηc
    eps_c2: float
    eps_cu: float
    n: float

    @property
    def fcd(self) -> float:
        return self.fck * 1000.0 / self.gama_c        # kPa (12.3.3)

    def tensao(self, eps):
        """σc (kPa, compressão positiva) para ε (encurtamento positivo); aceita vetor."""
        import numpy as np

        t = np.clip(np.asarray(eps, dtype=float) / self.eps_c2, 0.0, 1.0)
        return self.alfa_c * self.fcd * (1.0 - (1.0 - t) ** self.n)


@dataclass(frozen=True)
class ZonaComprimidaBase:
    """Estado da seção da base no ELU de uma combinação, em eixos GLOBAIS (m, kN), encurtamento e compressão positivos
    (D-244). ε(X, Y) = ε0 + kx·(X − Xp) + ky·(Y − Yp), com (Xp, Yp) a origem da seção do pilar.
    `linha_neutra`: os dois pontos extremos da reta ε = 0 dentro do contorno externo (None se não corta a seção).
    `poligonos` e `furos`: a parte comprimida (ε > 0) dos contornos externos e dos furos, sem o retângulo 0,8x.
    `rc` e `ponto_rc`: resultante do concreto comprimido (parábola-retângulo) e o seu ponto, descontada a área das
    barras como no equilíbrio (σs − σc nelas); rc + Σ forças nas barras = N, e o momento fecha com Mx e My."""
    plano: tuple[float, float, float]                     # (ε0, kx, ky), k em 1/m
    origem: tuple[float, float]                           # (Xp, Yp)
    linha_neutra: tuple[tuple[float, float], tuple[float, float]] | None
    poligonos: tuple[tuple[tuple[float, float], ...], ...]
    furos: tuple[tuple[tuple[float, float], ...], ...]
    rc: float
    ponto_rc: tuple[float, float] | None
    concreto: ConcretoArranque

    def eps(self, x: float, y: float) -> float:
        e0, kx, ky = self.plano
        return e0 + kx * (x - self.origem[0]) + ky * (y - self.origem[1])


@dataclass(frozen=True)
class ArranquePilar:
    pilar: str                     # mesmo id do `PilarNoBloco`
    cota_base: float               # m
    barras: tuple[BarraArranque, ...]
    forcas: dict                   # combinação → tupla de forças por barra (kN, tração negativa), na ordem de `barras`
    zonas: dict = field(default_factory=dict)   # combinação → ZonaComprimidaBase (D-244)
    # D-2070 (OBRA-7, 11/12/2026): arranque com a seção armada do pilar, para as forças saírem dos esforços que o bloco
    # usa em cada combinação (`com_esforcos`), e não só das combinações da base do pilar. `secao`: a seção da
    # calculadora (centroide na origem) com as barras na ordem de `barras`; `origem`: o centroide nos eixos em que vêm
    # as barras; `rotacao` (graus): da seção até esses eixos; `gama_n`: o γn que o bloco aplicou aos esforços
    secao: object = None
    origem: tuple[float, float] = (0.0, 0.0)
    rotacao: float = 0.0
    gama_n: float = 1.0

    def tracionadas(self, combinacao: str) -> list[int]:
        return [i for i, f in enumerate(self.forcas[combinacao]) if f < 0.0]

    def com_esforcos(self, combinacao: str, n: float, mx: float, my: float) -> "ArranquePilar":
        """D-2070: o arranque com as forças e a zona comprimida da `combinacao` para os esforços (N, Mx, My) no
        centroide, nos eixos das barras (convenção do cabeçalho), já com o γn do bloco. As forças vêm do plano de
        equilíbrio do ELU (17.2.2) da seção para os esforços sem o γn, multiplicadas por ele: a seção dimensionada
        resiste aos esforços sem γn, e o γn majora todas as forças internas na mesma proporção (o resto comprimido do
        bloco fica no mesmo ponto). Recusa (`SemEquilibrioNaBase`) se a seção não equilibra esses esforços."""
        if self.secao is None:
            raise ValueError(f"{self.pilar}: arranque sem a seção do pilar")
        g = self.gama_n
        esf = EsforcoPilar(self.pilar, "base", "base", self.cota_base, combinacao, N=n / g, Mx=mx / g, My=my / g)
        nucleo = esf.no_nucleo(self.rotacao)
        fs = tuple(g * f for f in forcas_nas_barras(self.secao, *nucleo))
        zona = zona_comprimida(self.secao, *nucleo, x0=self.origem[0], y0=self.origem[1], rotacao=self.rotacao)
        return replace(self, forcas={**self.forcas, combinacao: fs}, zonas={**self.zonas, combinacao: zona})


class SemEquilibrioNaBase(ValueError):
    """Os esforços de cálculo da base passam da capacidade da seção (sem plano de equilíbrio no ELU)."""


def _plano_elu(secao, n: float, mx: float, my: float):
    """Seção com o diagrama de ELU e o plano de equilíbrio (17.2.2) para os esforços do núcleo."""
    from estructo.concreto.secao.equilibrio import equilibrio
    from estructo.concreto.secao.materiais import DIAGRAMA_ELU
    from estructo.concreto.secao.momento_curvatura import _excesso

    elu = replace(secao, concreto=replace(secao.concreto, diagrama=DIAGRAMA_ELU, fluencia=0.0))
    r = equilibrio(elu, n, mx, my)
    if not r.convergiu:
        raise SemEquilibrioNaBase("sem plano de equilíbrio para os esforços da base")
    if _excesso(elu, r.plano) > 1e-9:
        raise SemEquilibrioNaBase("os esforços da base passam dos limites de deformação do ELU (17.2.2)")
    return elu, r.plano


def forcas_nas_barras(secao, n: float, mx: float, my: float) -> tuple[float, ...]:
    """Força no aço de cada barra (As·σs, kN, compressão positiva) no plano de equilíbrio do ELU (17.2.2) para os
    esforços do núcleo; recusa fora da capacidade ou além dos limites de deformação."""
    elu, p = _plano_elu(secao, n, mx, my)
    return tuple(float(b.area * b.aco.tensao(p.em(b.x, b.y))) for b in elu.barras)


def _corte_semiplano(anel, eps):
    """Parte do anel (lista de vértices) com eps(x, y) > 0 (Sutherland-Hodgman contra um semiplano)."""
    out = []
    m = len(anel)
    for i in range(m):
        a, b = anel[i], anel[(i + 1) % m]
        ea, eb = eps(*a), eps(*b)
        if ea > 0.0:
            out.append(a)
        if (ea > 0.0) != (eb > 0.0):
            t = ea / (ea - eb)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return out if len(out) >= 3 else None


def _linha_neutra(contornos, eps):
    """Extremos da reta ε = 0 sobre as arestas dos contornos externos (None se não corta)."""
    pts = []
    for anel in contornos:
        m = len(anel)
        for i in range(m):
            a, b = anel[i], anel[(i + 1) % m]
            ea, eb = eps(*a), eps(*b)
            if (ea > 0.0) != (eb > 0.0):
                t = ea / (ea - eb)
                pts.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    if len(pts) < 2:
        return None
    p0 = pts[0]
    d = max(pts, key=lambda q: math.hypot(q[0] - p0[0], q[1] - p0[1]))
    u = (d[0] - p0[0], d[1] - p0[1])
    proj = [(q[0] - p0[0]) * u[0] + (q[1] - p0[1]) * u[1] for q in pts]
    return pts[proj.index(min(proj))], pts[proj.index(max(proj))]


def zona_comprimida(secao, n: float, mx: float, my: float, *, x0: float = 0.0, y0: float = 0.0,
                    rotacao: float = 0.0) -> ZonaComprimidaBase:
    """Zona comprimida da seção (eixos locais do núcleo, esforços do núcleo) no plano de equilíbrio do ELU, passada
    para os eixos globais com a origem da seção em (x0, y0) e a seção girada de `rotacao` graus (D-244)."""
    from estructo.concreto.secao.integracao import _Funcao, _integrais_concreto

    elu, p = _plano_elu(secao, n, mx, my)
    conc = elu.concreto
    c, s = math.cos(math.radians(rotacao)), math.sin(math.radians(rotacao))

    def glob(u, v):
        return (x0 + c * u - s * v, y0 + s * u + c * v)

    # ε = e0 + φx·v + φy·u, com u = c·dX + s·dY e v = −s·dX + c·dY
    kx = p.phi_y * c - p.phi_x * s
    ky = p.phi_y * s + p.phi_x * c

    def eps_local(u, v):
        return float(p.em(u, v))

    i = _integrais_concreto(elu, p, _Funcao(conc.tensao, float(conc.n).is_integer()), conc.quebras())
    rc, su, sv = float(i[0, 0]), float(i[1, 0]), float(i[0, 1])
    if elu.descontar_concreto_nas_barras:                 # área das barras fora do concreto, como no equilíbrio
        for b in elu.barras:
            f = float(conc.tensao(p.em(b.x, b.y))) * b.area
            rc, su, sv = rc - f, su - f * b.x, sv - f * b.y
    ponto = glob(su / rc, sv / rc) if rc > 1e-9 else None

    def aneis(lista):
        out = []
        for anel in lista:
            corte = _corte_semiplano([tuple(map(float, q)) for q in anel], eps_local)
            if corte:
                out.append(tuple(glob(*q) for q in corte))
        return tuple(out)

    ln = _linha_neutra([[tuple(map(float, q)) for q in a] for a in elu.contornos], eps_local)
    ln = (glob(*ln[0]), glob(*ln[1])) if ln else None
    dc = ConcretoArranque(conc.fck, conc.gama_c, 0.85 * conc.eta_c, conc.eps_c2, conc.eps_cu, conc.n)
    return ZonaComprimidaBase((float(p.e0), float(kx), float(ky)), (x0, y0), ln, aneis(elu.contornos),
                              aneis(elu.furos), max(rc, 0.0), ponto, dc)


def arranque_da_secao(pilar: str, cota_base: float, secao, x: float, y: float, rotacao: float,
                      gama_n: float = 1.0) -> ArranquePilar:
    """D-2070: arranque sem combinações, com a seção armada do pilar (eixos da calculadora, centroide na origem) com o
    centroide em (x, y) e girada de `rotacao` graus nos eixos de chegada; as forças saem por combinação em
    `ArranquePilar.com_esforcos`."""
    c, s = math.cos(math.radians(rotacao)), math.sin(math.radians(rotacao))
    barras = tuple(BarraArranque(x + c * b.x - s * b.y, y + s * b.x + c * b.y, b.bitola_mm, pm6118.fyk_da_categoria(b.aco.fyk))
                   for b in secao.barras)
    return ArranquePilar(pilar, cota_base, barras, {}, {}, secao, (x, y), rotacao, gama_n)


def arranque(pilar: PilarEntrada) -> ArranquePilar:
    """Arranque do 1º lance para a fundação: barras da seção da base em posição global e, para cada combinação de
    ELU na base, a força em cada barra (tração negativa)."""
    la = pilar.lances[0]
    c, s = math.cos(math.radians(pilar.rotacao)), math.sin(math.radians(pilar.rotacao))
    barras = tuple(BarraArranque(pilar.x + c * b.x - s * b.y, pilar.y + s * b.x + c * b.y, b.bitola_mm, pm6118.fyk_da_categoria(b.aco.fyk))
                   for b in la.secao.barras)
    forcas, zonas = {}, {}
    for e in pilar.esforcos_base("ELU"):
        if e.combinacao in forcas:
            raise ValueError(f"{pilar.id}: combinação repetida na base: {e.combinacao}")
        esf = e.no_nucleo(pilar.rotacao)
        forcas[e.combinacao] = forcas_nas_barras(la.secao, *esf)
        zonas[e.combinacao] = zona_comprimida(la.secao, *esf, x0=pilar.x, y0=pilar.y, rotacao=pilar.rotacao)
    return ArranquePilar(pilar.id, la.cota_base, barras, forcas, zonas)
