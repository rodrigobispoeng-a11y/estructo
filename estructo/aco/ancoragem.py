"""MET.10d: chumbador em J, parabolt e chumbador químico no concreto, pela EN 1992-4:2018. Sem Qt.

A NBR 8800 só cobre o chumbador com porca e chapa da Tabela 18 (`base_pilar`). Para os outros, o CYPE Connect confere o aço e o concreto pela
EN 1992-4, e aqui se faz a mesma conta. Entradas em mm e MPa, forças em kN. Hipóteses na D-3058."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import ligacoes as lig
from estructo.aco.barras import Passo
from estructo.aco.ligacoes import ClasseParafuso, Conferencia
from estructo.concreto.ancoragem import eta3, fctm

NBR8800, GANCHO, PARABOLT, QUIMICO = "nbr8800", "gancho", "parabolt", "quimico"
TIPOS = {NBR8800: "Com porca e arruela embutidas (NBR 8800, Tabela 18)", GANCHO: "Gancho em J", PARABOLT: "Parabolt (expansão por torque)",
         QUIMICO: "Químico, com haste roscada"}
CURTO = {NBR8800: "NBR 8800", GANCHO: "em J", PARABOLT: "parabolt", QUIMICO: "químico"}
B7 = ClasseParafuso("ASTM A193 B7", 720, 860, 63.5)
A36 = ClasseParafuso("ASTM A36", 250, 400, 101.6)
ACOS = {GANCHO: (A36, ClasseParafuso("ASTM A572 Gr. 50", 345, 450, 101.6), ClasseParafuso("CA-50 nervurado", 500, 540, 40, nervurada=True)),
        PARABOLT: (ClasseParafuso("do catálogo", 400, 500, 24),),
        QUIMICO: (B7, ClasseParafuso("5.8", 400, 500, 30), A36)}
GAMA_CONCRETO = 1.5                                         # γMc = γMp = γc da EN 1992-4
ALFA_M = 1.0                                                # placa livre para girar no chumbador fletido, como no programa de referência
ELEMENTO = "Ancoragem"
NULA = 0.01                                                 # kN


def pino_de_dobramento(d: float, fyb: float) -> float:
    """mm, o diâmetro interno da dobra (NBR 6118, 9.4.2.3, conforme o aço)."""
    return d * ((8 if fyb >= 500 else 5) if d >= 20 else 5 if fyb >= 500 else 4)


@dataclass(frozen=True)
class Parabolt:
    """Valores de avaliação técnica: mm e kN, concreto C20/25."""
    hef: float
    furo: float                                             # na placa
    nrk_s: float
    nrk_p: tuple[float, float]                              # sem fissura e fissurado
    vrk_s: float
    m0: float                                               # N·m
    ccr_sp: float
    smin: float
    cmin: float
    hmin: float
    gama_ms: tuple[float, float] = (1.5, 1.25)               # tração e corte do aço


# ETA 24/0932: valores de partida, para trocar pelos do produto escolhido
PARABOLTS = {10.0: Parabolt(60, 12, 31.4, (18, 9.5), 17.4, 44.8, 150, 40, 45, 120), 12.0: Parabolt(70, 14, 40.4, (20, 12), 25.3, 78.6, 175, 60, 55, 140),
             16.0: Parabolt(85, 18, 72.7, (36, 25), 47.1, 199.8, 213, 65, 70, 170), 20.0: Parabolt(100, 22, 116.6, (48, 32), 73.1, 389.4, 250, 95, 95, 200),
             24.0: Parabolt(125, 26, 179.2, (55, 35), 84.7, 673.5, 280, 125, 125, 250)}
# BP.4: as barras, as hastes e os parabolts do escritório e do projeto; só `aco.meios_proprios` muda
_PROPRIOS: dict[str, ChumbadorProprio] = {}
DIAMETROS = {GANCHO: (12.7, 15.9, 19.05, 22.2, 25.4, 31.8, 38.1), PARABOLT: tuple(PARABOLTS), QUIMICO: (12.7, 15.9, 19.05, 22.2, 25.4, 31.8)}


@dataclass(frozen=True)
class ChumbadorProprio:
    tipo: str
    aco: ClasseParafuso
    tau: tuple[float, float] | None = None                  # do produto: sem fissura e fissurado
    gama_inst: float | None = None
    parabolts: dict[float, Parabolt] = field(default_factory=dict)


def definir_proprios(chumbadores) -> None:
    _PROPRIOS.clear()
    _PROPRIOS.update({c.aco.nome: c for c in chumbadores})


def nomes_proprios() -> tuple[str, ...]:
    return tuple(_PROPRIOS)


def proprio(nome: str) -> ChumbadorProprio | None:
    if nome not in _PROPRIOS and not any(a.nome == nome for t in ACOS.values() for a in t):
        lig.trazer_proprios()
    return _PROPRIOS.get(nome)


def acos_do(tipo: str) -> tuple[ClasseParafuso, ...]:
    """Os aços que o tipo aceita; no parabolt, os produtos."""
    return (*ACOS[tipo], *(c.aco for c in _PROPRIOS.values() if c.tipo == tipo))


def aco_do(tipo: str, nome: str) -> ClasseParafuso:
    """`ValueError` se o tipo não aceita o aço."""
    proprio(nome)
    a = next((a for a in acos_do(tipo) if a.nome == nome), None)
    if a is None:
        raise ValueError(f"aço de chumbador fora da lista: {nome or 'vazio'}")
    return a


def parabolts(produto: str = "") -> dict[float, Parabolt]:
    """A tabela do produto; sem nome, ou com o de fábrica, a de partida."""
    c = proprio(produto) if produto else None
    return c.parabolts if c is not None and c.tipo == PARABOLT else PARABOLTS


def diametros(tipo: str, aco: str = "") -> tuple[float, ...]:
    return tuple(parabolts(aco)) if tipo == PARABOLT else DIAMETROS[tipo]


@dataclass(frozen=True)
class Ancoragem:
    """O que é comum aos chumbadores da base."""
    tipo: str
    d: float
    aco: ClasseParafuso
    hef: float                                              # da face do bloco ao fundo do gancho, à ponta da haste ou ao cone do parabolt
    fissurado: bool = True
    tau: tuple[float, float] = (4.5, 1.4)                   # τRk sem fissura e fissurado: mínimos do ACI 318-19, Tabela 17.6.5.2.5, sem o dado do produto
    nrk_p: float = 0.0                                      # arrancamento do parabolt, com o concreto no estado escolhido
    gama_inst: float = 1.0
    fendilhamento: bool = True                              # 7.2.1.7 (2): dispensa-se com concreto fissurado e armadura que limita as fissuras a 0,3 mm

    @property
    def catalogo(self) -> Parabolt | None:
        return parabolts(self.aco.nome)[self.d] if self.tipo == PARABOLT else None

    @property
    def area(self) -> float:
        return 0.75 * lig.area_bruta(self.d)

    @property
    def pino(self) -> float:
        """Diâmetro interno da dobra do gancho (NBR 6118, 9.4.2.3, conforme o aço)."""
        return pino_de_dobramento(self.d, self.aco.fyb)

    @property
    def reto(self) -> float:
        """Trecho reto do gancho, o que conta na aderência."""
        return self.hef - self.d - self.pino / 2

    @property
    def alongado(self) -> float:
        """mm de haste que se alongam dentro do bloco, com a força inteira: 8 diâmetros (EN 1993-1-8, 6.2.6.12), ou o embutimento, se menor. No programa
        de referência a força do gancho não muda com o comprimento nem com a forma da ponta (D-3058)."""
        return min(self.hef, 8 * self.d)

    @property
    def nrk_s(self) -> float:
        return self.catalogo.nrk_s if self.catalogo else self.area * self.aco.fub / 1000

    @property
    def gama_ms(self) -> tuple[float, float]:
        """EN 1992-4, Tabela 4.1: tração e corte; no parabolt, os da avaliação técnica."""
        if self.catalogo:
            return self.catalogo.gama_ms
        k = self.aco.fub / self.aco.fyb
        return max(1.4, 1.2 * k), max(1.25, k) if self.aco.fub <= 800 and k >= 1.25 else 1.5

    @property
    def nrd_s(self) -> float:
        return self.nrk_s / self.gama_ms[0]

    @property
    def vrk_s(self) -> float:
        return self.catalogo.vrk_s if self.catalogo else (0.6 if self.aco.fub <= 500 else 0.5) * self.area * self.aco.fub / 1000

    def ccr_sp(self, h: float) -> float:
        """Distância à borda do fendilhamento num bloco de altura h: a do cone no gancho, a do catálogo no parabolt; no químico, a expressão usual das
        avaliações técnicas de resinas."""
        if self.tipo == QUIMICO:
            return min(2.26 * self.hef, max(self.hef, 4.6 * self.hef - 1.8 * h))
        return self.catalogo.ccr_sp * self.hef / self.catalogo.hef if self.catalogo else 1.5 * self.hef

    @property
    def furo(self) -> float:
        """Na placa de base; no gancho há a folga da concretagem, coberta por arruela especial."""
        if self.catalogo:
            return self.catalogo.furo
        from estructo.aco.base_pilar import TABELA_18
        if self.tipo == GANCHO:
            return TABELA_18[self.d].furo if self.d in TABELA_18 else math.ceil(self.d + 10)
        return math.ceil(self.d + (2 if self.d <= 24 else 3))

    @property
    def arruela(self) -> tuple[float, float]:
        """(lado, espessura)"""
        from estructo.aco.base_pilar import TABELA_18
        if self.tipo == GANCHO:
            return (TABELA_18[self.d].lado_arruela, TABELA_18[self.d].t_arruela) if self.d in TABELA_18 else (45.0, 6.3)
        return 2.0 * self.d, max(3.0, round(0.15 * self.d, 1))


# ------------------------------------------------------------------------------------------------ geometria do grupo
@dataclass(frozen=True)
class Grupo:
    """Posições em mm, do centro do bloco de bx × by. `vizinhos`: os chumbadores de cada uma das outras bases no mesmo bloco (D-3554)."""
    pts: np.ndarray
    bx: float
    by: float
    vizinhos: tuple[np.ndarray, ...] = ()

    @property
    def bordas(self) -> tuple[float, ...]:
        (x0, y0), (x1, y1) = self.pts.min(axis=0), self.pts.max(axis=0)
        return self.bx / 2 - x1, self.bx / 2 + x0, self.by / 2 - y1, self.by / 2 + y0

    @property
    def espacamentos(self) -> list[float]:
        return [float(s) for k in (0, 1) for s in np.diff(np.unique(np.round(self.pts[:, k], 3)))]

    def reduzir(self, hef: float, ccr: float) -> float:
        """7.2.1.4 (8): com três ou mais bordas a menos de ccr, o cone não se forma inteiro e hef cai para h'ef."""
        perto = [c for c in self.bordas if c < ccr]
        if len(perto) < 3:
            return hef
        ate_eles = [min(math.dist(p, q) for p in self.pts for v in self.vizinhos for q in v)] if self.vizinhos else []
        s = [v for v in (*self.espacamentos, *ate_eles) if v <= 2 * ccr]
        return min(hef, hef * max([max(perto) / ccr, *(v / (2 * ccr) for v in s)]))

    def area(self, ccr: float) -> float:
        """O que se projeta do cone dentro do bloco. Onde ele encontra o de outra base, cada uma fica com o lado mais perto dos chumbadores dela, todos
        tomados como tracionados."""
        from shapely.geometry import box
        from shapely.ops import unary_union
        return unary_union([_deste_lado(box(x - ccr, y - ccr, x + ccr, y + ccr), (x, y), (q for v in self.vizinhos for q in v)) for x, y in self.pts]).intersection(
            box(-self.bx / 2, -self.by / 2, self.bx / 2, self.by / 2)).area

    def psi_s(self, ccr: float) -> float:
        return min(1.0, 0.7 + 0.3 * min(self.bordas) / ccr)

    def psi_ec(self, e, scr: float) -> float:
        return float(np.prod([1 / (1 + 2 * abs(v) / scr) for v in e]))


def _deste_lado(area, p, vizinhos):
    """A parte de `area` mais perto de `p` que de qualquer dos `vizinhos`."""
    from shapely.geometry import Polygon
    p = np.asarray(p, float)
    x0, y0, x1, y1 = area.bounds
    longe = 4 * math.hypot(x1 - x0, y1 - y0)
    for q in vizinhos:
        d = float(np.linalg.norm(q - p))
        if d >= longe:
            continue
        n = (q - p) / d if d > 1e-6 else np.array([1.0, 0.0])
        t, m = longe * np.array([-n[1], n[0]]), (p + q) / 2
        area = area.intersection(Polygon([m + t, m - t, m - t - longe * n, m + t - longe * n]))
    return area


def _sem_a_vizinha(g: Grupo, ccr: float, ac: float) -> list[tuple]:
    """O passo que mostra, na memória, a área antes de repartir com a base ao lado; nenhum quando os cones não se encontram."""
    if not g.vizinhos:
        return []
    inteira = Grupo(g.pts, g.bx, g.by).area(ccr)
    return [("Ac sem a base vizinha", inteira, "mm²")] if inteira > ac + 1.0 else []


def ate_a_vizinha(b, p) -> float | None:
    """mm, do chumbador em `p` ao mais próximo de outra base; None sem base ao lado."""
    return min((math.dist(p, q) for no in b.vizinhas for v in no for q in v.chumbadores), default=None)


def _passos(*itens) -> tuple[Passo, ...]:
    return tuple(Passo(*i) for i in itens)


def cone(a: Ancoragem, g: Grupo, fck: float, e=(0.0, 0.0), n: float = 0.0, ccr_sp: float | None = None, limite: float = math.inf) -> Conferencia:
    """7.2.1.4: NRk,c = k1·√fck·hef^1,5·(Ac/A0)·ψs·ψre·ψec. Com `ccr_sp`, o fendilhamento de 7.2.1.7, que limita a resistência inicial ao
    arrancamento de um chumbador (`limite`) e troca a distância característica."""
    razao = (1.5 * a.hef if ccr_sp is None else ccr_sp) / a.hef
    hef = g.reduzir(a.hef, razao * a.hef)
    ccr = razao * hef
    k1 = {(True, True): 8.9, (True, False): 12.7, (False, True): 7.7, (False, False): 11.0}[a.tipo == GANCHO, a.fissurado]
    n0 = min(k1 * math.sqrt(fck) * hef ** 1.5 / 1000, limite)
    ac, a0, s, re, ec = g.area(ccr), (2 * ccr) ** 2, g.psi_s(ccr), min(1.0, 0.5 + hef / 200), g.psi_ec(e, 2 * ccr)
    nrk, gama = n0 * ac / a0 * s * re * ec, GAMA_CONCRETO * a.gama_inst
    titulo, item = ("Cone de concreto", "EN 1992-4, 7.2.1.4") if ccr_sp is None else ("Fendilhamento", "EN 1992-4, 7.2.1.7")
    return Conferencia(titulo, item, n, nrk / gama, passos=_passos(
        ("hef", hef, "mm"), ("k1", k1), ("N0Rk", n0, "kN"), ("ccr", ccr, "mm"), *_sem_a_vizinha(g, ccr, ac), ("Ac", ac, "mm²"), ("A0", a0, "mm²"), ("ψs", s),
        ("ψre", re), ("ψec", ec), ("γM", gama)))


def aderencia(a: Ancoragem, fck: float) -> float:
    """NBR 6118, 9.3.2.1, com o γc desta conferência: barra lisa η1 = 1,0; nervurada, 2,25; boa aderência."""
    return (2.25 if a.aco.nervurada else 1.0) * eta3(a.d) * 0.7 * fctm(min(fck, 60)) / GAMA_CONCRETO


def arrancamento(a: Ancoragem, fck: float, n: float = 0.0) -> Conferencia:
    """7.2.1.5 no gancho, pela aderência do trecho reto e sem contar a dobra (α1 = 1, como no programa de referência); no parabolt, o valor da avaliação
    técnica."""
    if a.tipo == GANCHO:
        fbd = aderencia(a, fck)
        return Conferencia("Arrancamento", "EN 1992-4, 7.2.1.5", n, math.pi * a.d * a.reto * fbd / 1000, passos=_passos(
            ("Trecho reto", a.reto, "mm"), ("d", a.d, "mm"), ("fbd", fbd, "MPa")))
    gama = GAMA_CONCRETO * a.gama_inst
    return Conferencia("Arrancamento", "EN 1992-4, 7.2.1.5", n, a.nrk_p / gama, passos=_passos(("NRk,p", a.nrk_p, "kN"), ("γM", gama)))


def aderencia_e_cone(a: Ancoragem, g: Grupo, fck: float, e=(0.0, 0.0), n: float = 0.0) -> Conferencia:
    """7.2.1.6: chumbador químico, a aderência da resina combinada com o cone do grupo."""
    tau, k3 = a.tau[a.fissurado], 7.7 if a.fissurado else 11.0
    scr = lambda h: min(7.3 * a.d * math.sqrt(a.tau[0]), 3 * h)  # noqa: E731
    hef = g.reduzir(a.hef, scr(a.hef) / 2)
    s, m = scr(hef), len(g.pts)
    tau_c = k3 / (math.pi * a.d) * math.sqrt(hef * fck)
    g0 = max(1.0, math.sqrt(m) - (math.sqrt(m) - 1) * (tau / tau_c) ** 1.5)
    medio = float(np.mean(g.espacamentos)) if g.espacamentos else 0.0
    pg = max(1.0, g0 - math.sqrt(medio / s) * (g0 - 1))
    n0 = math.pi * a.d * hef * tau / 1000
    ap, a0, ps, re, ec = g.area(s / 2), s * s, g.psi_s(s / 2), min(1.0, 0.5 + hef / 200), g.psi_ec(e, s)
    gama = GAMA_CONCRETO * a.gama_inst
    return Conferencia("Aderência da resina com o cone", "EN 1992-4, 7.2.1.6", n, n0 * ap / a0 * pg * ps * re * ec / gama, passos=_passos(
        ("hef", hef, "mm"), ("τRk", tau, "MPa"), ("N0Rk,p", n0, "kN"), ("scr,Np", s, "mm"), ("Ap", ap, "mm²"), ("A0", a0, "mm²"), ("ψg", pg), ("ψs", ps),
        ("ψre", re), ("ψec", ec), ("γM", gama)))


def aco_tracao(a: Ancoragem, n: float) -> Conferencia:
    return Conferencia("Tração no chumbador", "EN 1992-4, 7.2.1.3", n, a.nrd_s, passos=_passos(
        *(() if a.catalogo else (("As", a.area, "mm²"), ("fuk", a.aco.fub, "MPa"))), ("NRk,s", a.nrk_s, "kN"), ("γMs", a.gama_ms[0])))


def com_braco(a: Ancoragem, argamassa: float) -> bool:
    return a.tipo == GANCHO or argamassa > a.d / 2


def aco_corte(a: Ancoragem, v: float, n: float, argamassa: float, t: float) -> Conferencia:
    """7.2.2.3: no furo justo, sem alavanca até d/2 de argamassa, com 0,8 pela camada dela (hipótese nossa); acima disso o chumbador trabalha fletido do
    concreto ao meio da placa e perde o que a tração já gasta. O gancho não encosta na placa: vai sempre fletido até a arruela soldada."""
    direto = a.vrk_s * (0.8 if argamassa > 0 else 1.0)
    if not com_braco(a, argamassa):
        rk, extra = direto, ()
    else:
        ds = math.sqrt(4 * a.area / math.pi)
        m0 = a.catalogo.m0 / 1000 if a.catalogo else 1.2 * math.pi * ds ** 3 / 32 * a.aco.fub / 1e6                       # kN·m
        la = a.d / 2 + argamassa + (t + a.arruela[1] / 2 if a.tipo == GANCHO else t / 2)
        m = m0 * max(0.0, 1 - n / a.nrd_s)
        rk, extra = min(direto, 1000 * ALFA_M * m / la), (("Braço", la, "mm"), ("M0Rk,s", m0, "kN·m"), ("MRk,s", m, "kN·m"))
    return Conferencia("Cortante no chumbador", "EN 1992-4, 7.2.2.3", v, rk / a.gama_ms[1], passos=_passos(
        ("V0Rk,s", a.vrk_s, "kN"), *extra, ("γMs", a.gama_ms[1])))


def alavanca(a: Ancoragem, g: Grupo, fck: float, v: float, e=(0.0, 0.0)) -> Conferencia:
    """7.2.2.4: VRk,cp = k8·NRk, com o cone, ou com a aderência no químico quando ela é menor. γinst não entra no cortante."""
    k8 = 1.0 if a.hef < 60 else 2.0
    c = [cone(a, g, fck, e)] + ([aderencia_e_cone(a, g, fck, e)] if a.tipo == QUIMICO else [])
    nrk = min(x.rd for x in c) * GAMA_CONCRETO * a.gama_inst
    return Conferencia("Ruptura do concreto por alavanca", "EN 1992-4, 7.2.2.4", v, k8 * nrk / GAMA_CONCRETO, passos=_passos(
        ("k8", k8), ("NRk", nrk, "kN"), ("γM", GAMA_CONCRETO)))


def borda(a: Ancoragem, g: Grupo, fck: float, h: float, v: float, direcao, e: float = 0.0, longe: float = math.inf) -> Conferencia:
    """7.2.2.5: a borda mais fraca entre as que o cortante empurra; todo ele vai na fila de chumbadores junto dela. `direcao` nula (só torção):
    todas as bordas, com o cortante perpendicular a elas. Na borda de que ele se afasta fica só a parcela paralela, com ψα = 2. Com outras bases no bloco,
    a ruptura que sai de uma leva as que estão entre ela e a borda, e cada uma fica com a sua parte: vale a pior das rupturas que levam esta (D-3554). A borda a
    `longe` mm ou mais não entra quando há outra mais perto (D-4447)."""
    pior = None
    for k, sinal in ((0, 1), (0, -1), (1, 1), (1, -1)):
        cos = 1.0 if direcao is None else sinal * float(direcao[k])
        sen, fv = math.sqrt(max(0.0, 1 - cos * cos)), v
        if cos < -1e-6:
            cos, sen, fv = 0.0, 1.0, v * sen
            if fv <= 1e-6 * v:
                continue
        if min(g.bordas) < longe <= g.bordas[2 * k + (sinal < 0)]:
            continue
        lado, trans = (g.bx, g.by) if k == 0 else (g.by, g.bx)
        filas = []                                                                        # (c1, posições ao longo da borda) desta base e das outras
        for pts in (g.pts, *g.vizinhos):
            x = sinal * pts[:, k]
            filas.append((lado / 2 - float(x.max()), np.sort(np.unique(np.round(pts[x > x.max() - 1.0, 1 - k], 3)))))
        r0, c1, lf, v0, ac, a0, ps, ph, n = min((r for c in {c for c, _ in filas if c >= filas[0][0]}
                                                if (r := _da_borda(a, fck, h, trans, c, filas))), key=lambda r: r[0] / (1 + 2 * abs(e) / (3 * r[1])))
        pa = max(1.0, 1 / math.sqrt(cos * cos + sen * sen / 4)) if cos < 1 else 1.0
        pe = 1 / (1 + 2 * abs(e) / (3 * c1))
        rd = r0 * pa * pe / GAMA_CONCRETO
        if pior is None or fv / rd > pior.aproveitamento:
            pior = Conferencia("Ruptura da borda do concreto", "EN 1992-4, 7.2.2.5", fv, rd, passos=_passos(
                ("c1", c1, "mm"), ("lf", lf, "mm"), ("V0Rk,c", v0, "kN"), *([("Bases na mesma ruptura", n)] if n > 1 else []),
                ("Ac", ac, "mm²"), ("A0", a0, "mm²"), ("ψs", ps), ("ψh", ph), ("ψα", pa), ("ψec", pe), ("γM", GAMA_CONCRETO)))
    # o cortante foge da única borda próxima: valem as de longe
    return borda(a, g, fck, h, v, direcao, e) if pior is None and longe < math.inf else pior


def _da_borda(a: Ancoragem, fck: float, h: float, trans: float, c1: float, filas) -> tuple[float, ...] | None:
    """(V0·Ac/A0·ψs·ψh em kN, c1, lf, V0, Ac, A0, ψs, ψh, bases) da ruptura que sai a `c1` da borda, de comprimento `trans`, na parte da primeira das `filas`.
    A largura que várias bases disputam se divide por igual entre elas; None quando a ruptura das que estão a `c1` não chega à primeira."""
    faixas = lambda ys, c: [(max(y - 1.5 * c, -trans / 2), min(y + 1.5 * c, trans / 2)) for y in ys]  # noqa: E731
    na_ruptura = [i for i, (c, _) in enumerate(filas) if c <= c1]
    juntas, novas = {0}, {0}
    while novas:                                                                          # as que se encostam, de uma em uma, a partir desta
        minhas = [f for i in novas for f in faixas(filas[i][1], c1)]
        novas = {i for i in na_ruptura if i not in juntas and any(p < d and q < b for p, b in minhas for q, d in faixas(filas[i][1], c1))}
        juntas |= novas
    if not any(filas[i][0] == c1 for i in juntas):
        return None
    todas = np.unique(np.concatenate([filas[i][1] for i in juntas]))
    ca, cb = trans / 2 - todas[-1], trans / 2 + todas[0]
    if h < 1.5 * c1 and max(ca, cb) < 1.5 * c1:                                           # bloco estreito e raso, 7.2.2.5 (13)
        s2 = max(np.diff(todas), default=0.0)
        c1 = min(c1, max(max(ca, cb) / 1.5, h / 1.5, (s2 if s2 <= 3 * c1 else 0.0) / 3))
    lf = min(a.hef, 12 * a.d) if a.d <= 24 else min(a.hef, max(8 * a.d, 300.0))
    alfa, beta = 0.1 * math.sqrt(lf / c1), 0.1 * (a.d / c1) ** 0.2
    v0 = (1.7 if a.fissurado else 2.4) * a.d ** alfa * lf ** beta * math.sqrt(fck) * c1 ** 1.5 / 1000
    de_cada = [faixas(filas[i][1], c1) for i in sorted(juntas)]                           # a primeira é a desta base
    cortes = np.unique([v for fs in de_cada for f in fs for v in f])
    larg = 0.0
    for p, q in zip(cortes, cortes[1:]):
        dentro = [any(b <= (p + q) / 2 <= d for b, d in fs) for fs in de_cada]
        larg += (q - p) / sum(dentro) if dentro[0] else 0.0
    ac, a0 = larg * min(1.5 * c1, h), 4.5 * c1 * c1
    ps, ph = min(1.0, 0.7 + 0.3 * min(ca, cb) / (1.5 * c1)), max(1.0, math.sqrt(1.5 * c1 / h))
    return v0 * ac / a0 * ps * ph, c1, lf, v0, ac, a0, ps, ph, len(juntas)


# ------------------------------------------------------------------------------------------------ da base
def verificar(b, e) -> list[tuple[str, str, Conferencia]]:
    """(grupo, elemento, conferência) de um caso: cada chumbador e o grupo no concreto. `b` e `e` são a Base e o EsforcoBase."""
    a, r = b.ancoragem, []
    pos = np.array([1000 * np.asarray(c.centro, float)[:2] for c in b.chumbadores])
    n = np.array([e.chumbadores[c.nome][0] for c in b.chumbadores])
    v = np.array([e.cortes.get(c.nome, (0.0, 0.0)) for c in b.chumbadores], float)
    leva_corte = b.cortante == "arruelas"
    isolado = []
    for i, c in enumerate(b.chumbadores):
        fv = float(np.linalg.norm(v[i]))
        r.append(("Chumbadores", c.nome, aco_tracao(a, n[i])))
        if a.tipo != QUIMICO:
            isolado.append(arrancamento(a, b.fck, n[i]))
            r.append(("Chumbadores", c.nome, isolado[-1]))
        if leva_corte:
            x = aco_corte(a, fv, n[i], b.argamassa, b.t)
            r.append(("Chumbadores", c.nome, x))
            if not com_braco(a, b.argamassa):                                             # fletido, a tração já entrou no momento resistente
                r.append(("Chumbadores", c.nome, Conferencia("Tração com cortante no aço", "EN 1992-4, 7.2.3", (n[i] / a.nrd_s) ** 2 + x.aproveitamento ** 2,
                                                            1.0, "")))
    puxados, no_bloco, ao_lado = n > NULA, b.do_bloco(pos), b.ao_lado()
    do_pior = lambda conta: max(map(conta, ao_lado), key=lambda c: c.aproveitamento)  # noqa: E731 — dos nós que usam o detalhe, o de vizinhas mais próximas
    tracao, corte = [], []
    if puxados.any():
        total = float(n[puxados].sum())
        g = lambda v: Grupo(no_bloco[puxados], b.bx, b.by, v)  # noqa: E731
        ex = n[puxados] @ pos[puxados] / total - pos[puxados].mean(axis=0)
        tracao.append(do_pior(lambda v: cone(a, g(v), b.fck, ex, total)))
        if a.tipo == QUIMICO:
            tracao.append(do_pior(lambda v: aderencia_e_cone(a, g(v), b.fck, ex, total)))
        gama, ccr_sp = GAMA_CONCRETO * a.gama_inst, a.ccr_sp(b.altura)
        limite = (math.pi * a.d * a.hef * a.tau[a.fissurado] / 1000 if a.tipo == QUIMICO else isolado[0].rd * gama)
        if (a.fendilhamento or not a.fissurado) and min(g(ao_lado[0]).bordas) < 1.2 * ccr_sp:
            tracao.append(do_pior(lambda v: cone(a, g(v), b.fck, ex, total, ccr_sp, limite)))
    if leva_corte and np.abs(v).sum() > NULA:
        soma = v.sum(axis=0)
        q, braco = pos - pos.mean(axis=0), 0.0
        fv = float(np.linalg.norm(soma))
        torcao = abs(float((q[:, 0] * v[:, 1] - q[:, 1] * v[:, 0]).sum()))
        direcao = None
        if fv > NULA and torcao / fv <= max(np.ptp(pos, axis=0)) / 2:
            direcao, braco = soma / fv, torcao / fv
        else:                                                                             # quase só torção: a soma dos módulos, em qualquer direção
            fv = float(np.linalg.norm(v, axis=1).sum())
        ev = (0.0, 0.0) if direcao is None else (braco * abs(direcao[1]), braco * abs(direcao[0]))
        corte += [do_pior(lambda w: alavanca(a, Grupo(no_bloco, b.bx, b.by, w), b.fck, fv, ev)),
                  do_pior(lambda w: borda(a, Grupo(no_bloco, b.bx, b.by, w), b.fck, b.altura, fv, direcao, braco, max(10 * a.hef, 60 * a.d) if b.em_viga else math.inf))]
    r += [("Concreto", ELEMENTO, x) for x in tracao + corte]
    if tracao and corte:
        bn = max(x.aproveitamento for x in tracao + isolado)
        bv = max(x.aproveitamento for x in corte)
        r.append(("Concreto", ELEMENTO, Conferencia("Tração com cortante no concreto", "EN 1992-4, 7.2.3", bn ** 1.5 + bv ** 1.5, 1.0, "",
                                                    passos=_passos(("βN", bn), ("βV", bv)))))
    return r


def disposicoes(b) -> list[tuple[str, Conferencia]]:
    a, r = b.ancoragem, []
    minimo = lambda t, item, v, lim: Conferencia(t, item, v, lim, "mm", False)  # noqa: E731
    pos = np.array([1000 * np.asarray(c.centro, float)[:2] for c in b.chumbadores])
    fonte = {GANCHO: "EN 1992-4, 7.2.2.5", PARABOLT: "avaliação técnica", QUIMICO: "avaliação técnica"}[a.tipo]
    smin = a.catalogo.smin if a.catalogo else 6 * a.d if a.tipo == QUIMICO else 4 * a.d
    no_bloco = np.abs(b.do_bloco(pos))
    for i, c in enumerate(b.chumbadores):
        x, y = np.abs(pos[i])
        cb = min(b.bx / 2 - no_bloco[i][0], b.by / 2 - no_bloco[i][1])
        r.append((c.nome, lig.distancia_a_borda(min(b.lx / 2 - x, b.ly / 2 - y), a.d)))
        r.append((c.nome, minimo("Cobrimento lateral", "NBR 6118, 7.4", cb - a.d / 2, 30.0) if a.tipo == GANCHO else
                  minimo("Distância à face do bloco", fonte, cb, a.catalogo.cmin if a.catalogo else 4 * a.d)))
        dist = [float(np.linalg.norm(pos[i] - q)) for j, q in enumerate(pos) if j != i]
        if dist:
            r.append((c.nome, minimo("Distância entre chumbadores", fonte, min(dist), smin)))
        if (d := ate_a_vizinha(b, pos[i])) is not None:
            r.append((c.nome, minimo("Distância ao chumbador da base vizinha", fonte, d, smin)))
        if a.catalogo:
            r.append((c.nome, minimo("Embutimento mínimo", "EN 1992-4, 1.4", a.hef, 40.0)))
        if a.tipo == QUIMICO:
            r += [(c.nome, minimo("Embutimento mínimo", "ACI 318-19, 17.3.3", a.hef, 4 * a.d)),
                  (c.nome, Conferencia("Embutimento máximo", "ACI 318-19, 17.3.3", a.hef, 20 * a.d, "mm"))]
    hmin = max(a.catalogo.hmin, a.catalogo.hmin * a.hef / a.catalogo.hef) if a.catalogo else a.hef + (max(30.0, 2 * a.furo) if a.tipo == QUIMICO else 50.0)
    r.append(("Bloco", minimo("Altura do bloco", fonte if a.tipo != GANCHO else "NBR 6118, 7.4", b.altura, hmin)))
    return r
