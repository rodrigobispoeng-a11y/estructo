"""V.4: motor do VigaCalc (`els.py` do FNSvigas, `b2f2dfd`, D-281), sem mudar o cálculo.
Estados-limites de serviço de uma seção de viga (NBR 6118:2023 + Emenda 1 de 2026, 17.3): momento de fissuração,
seção fissurada no estádio II, abertura de fissuras (17.3.3) e flecha imediata e diferida no
tempo (17.3.2). Sem Qt.

Unidades internas: kN, cm e kN/cm²; módulos de elasticidade em MPa só nas funções de material.
As decisões D19 a D24 citadas são as do app (seção 6 do PLANEJAMENTO.md do FNSvigas).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc
from estructo.normas import materiais_6118 as mt
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm

# ---------------------------------------------------------------- tabelas

# αE do módulo de elasticidade pelo tipo de agregado graúdo (8.2.8)
AGREGADOS = {
    "basalto": (1.2, "Basalto ou diabásio (αE = 1,2)"),
    "granito": (1.0, "Granito ou gnaisse (αE = 1,0)"),
    "calcario": (0.9, "Calcário (αE = 0,9)"),
    "arenito": (0.7, "Arenito (αE = 0,7)"),
}
# ψ1 e ψ2 das cargas de utilização de edificações (Tabela 11.2)
USOS = {
    "residencial": (0.4, 0.3, "Residencial (ψ1 = 0,4; ψ2 = 0,3)"),
    "comercial": (0.6, 0.4, "Comercial e público (ψ1 = 0,6; ψ2 = 0,4)"),
    "garagem": (0.7, 0.6, "Garagens e arquivos (ψ1 = 0,7; ψ2 = 0,6)"),
}
# abertura característica máxima das fissuras no concreto armado (Tabela 13.4), mm
CAA = {"I": 0.4, "II": 0.3, "III": 0.3, "IV": 0.2}
# limites de flecha (Tabela 13.3): denominador de ℓ e teto absoluto (cm)
LIMITES_FLECHA = {
    250: ("ℓ/250 (aceitabilidade visual)", None),
    350: ("ℓ/350 (pisos planos, forros com revestimento colado)", None),
    500: ("ℓ/500 ≤ 10 mm (alvenaria, caixilhos e revestimentos)", 1.0),
}
# coeficiente de aderência η1 da barra tracionada (9.3.2.1)
# CA-60 com 1,0 (liso), a hipótese conservadora de `concreto.ancoragem` (D-572); o app usava 1,4 (entalhado)
ETA1 = {a: anc.ETA1[a] for a in ("CA-50", "CA-60")}
# carga uniforme: a = β·Ma·ℓ²/EI, com Ma o momento do vão (ou do engaste no balanço) (D23)
BETA = {
    "biapoiado": (5.0 / 48.0, "5/48", "biapoiada: a = 5·p·ℓ⁴/(384·EI), Ma = p·ℓ²/8"),
    "uma_extremidade": (128.0 / 1665.0, "128/1665",
                        "apoiada e engastada: a = p·ℓ⁴/(185·EI), Ma = 9·p·ℓ²/128"),
    "duas_extremidades": (1.0 / 16.0, "1/16",
                          "biengastada: a = p·ℓ⁴/(384·EI), Ma = p·ℓ²/24"),
    "balanco": (0.25, "1/4", "balanço: a = p·ℓ⁴/(8·EI), Ma = p·ℓ²/2 (no engaste)"),
}
T_FINAL = 70.0           # meses: ξ(t) = 2 a partir de 70 meses (D24)


# ---------------------------------------------------------------- materiais


@dataclass(frozen=True)
class Modulo:
    alpha_e: float           # αE do agregado
    eci: float               # MPa
    alpha_i: float
    ecs: float               # MPa


def modulo(fck: float, agregado: str) -> Modulo:
    """Módulos de elasticidade inicial e secante do concreto (8.2.8)."""
    a_e = AGREGADOS[agregado][0]
    eci = mt.eci(fck, a_e)                       # `normas.materiais_6118` (otimização, item 5)
    ai = mt.alfa_i(fck)
    return Modulo(a_e, eci, ai, ai * eci)


def xi(t: float) -> float:
    """Coeficiente ξ(t) da flecha diferida, t em meses (17.3.2.1.2, Tabela 17.1)."""
    if t <= 0:
        return 0.0
    if t > T_FINAL:
        return 2.0
    return 0.68 * 0.996 ** t * t ** 0.32


# ---------------------------------------------------------------- estádio II


@dataclass(frozen=True)
class Estadio2:
    x: float                 # cm, a partir da face comprimida
    i: float                 # cm⁴, seção fissurada homogeneizada
    ae: float                # αe = Es/Ecs


def _faixas(sec: fx.Secao, positivo: bool) -> list[tuple[float, float, float]]:
    """Faixas de concreto (início, fim, largura) a partir da face comprimida."""
    if sec.tipo != pm.SECAO_T:
        return [(0.0, sec.h, sec.bw)]
    if positivo:
        return [(0.0, sec.hf, sec.bf), (sec.hf, sec.h, sec.bw)]
    return [(0.0, sec.h - sec.hf, sec.bw), (sec.h - sec.hf, sec.h, sec.bf)]


_ESTADIO2: dict = {}


def estadio2(sec: fx.Secao, positivo: bool, ae: float, as_t: float, d: float,
             as_c: float = 0.0, dc: float = 0.0) -> Estadio2:
    """Linha neutra e inércia da seção fissurada (concreto à tração desprezado, materiais
    elásticos, aço homogeneizado por αe; As′ entra com αe, como no Bastos). PG.41 (11/12/2026): a fissuração da viga
    pede a mesma seção com a mesma armadura em centenas de pontos; o resultado fica guardado pelo valor dos
    argumentos (com o tipo e o sinal do zero de cada um), a mesma conta."""
    valores = (sec.bw, sec.h, sec.bf, sec.hf, positivo, ae, as_t, d, as_c, dc)
    chave = valores + tuple([(i, type(v)) for i, v in enumerate(valores)
                             if type(v) is not float or (v == 0.0 and math.copysign(1.0, v) < 0.0)])
    r = _ESTADIO2.get(chave)
    if r is None:
        if len(_ESTADIO2) >= 50_000:
            _ESTADIO2.clear()
        r = _ESTADIO2[chave] = _estadio2(sec, positivo, ae, as_t, d, as_c, dc)
    return r


def _estadio2(sec: fx.Secao, positivo: bool, ae: float, as_t: float, d: float,
              as_c: float = 0.0, dc: float = 0.0) -> Estadio2:
    faixas = _faixas(sec, positivo)

    def comprimidas(x: float) -> list[tuple[float, float, float]]:
        return [(y0, min(y1, x), b) for y0, y1, b in faixas if y0 < x]

    def estatico(x: float) -> float:
        s = sum(b * (y1 - y0) * (x - (y0 + y1) / 2.0) for y0, y1, b in comprimidas(x))
        return s + ae * as_c * (x - dc) - ae * as_t * (d - x)

    lo, hi = 0.0, d
    for _ in range(200):
        x = (lo + hi) / 2.0
        if estatico(x) > 0:
            hi = x
        else:
            lo = x
    x = (lo + hi) / 2.0
    i = sum(b * (y1 - y0) ** 3 / 12.0 + b * (y1 - y0) * (x - (y0 + y1) / 2.0) ** 2
            for y0, y1, b in comprimidas(x))
    i += ae * as_t * (d - x) ** 2 + ae * as_c * (x - dc) ** 2
    return Estadio2(x, i, ae)


def fator_forma(sec: fx.Secao, positivo: bool) -> float:
    """α de 17.3.1: 1,5 retangular, 1,2 T com a mesa comprimida, 1,3 T com a mesa tracionada
    (comporta-se como T invertido) (D21)."""
    if sec.tipo != pm.SECAO_T:
        return 1.5
    return 1.2 if positivo else 1.3


def momento_fissuracao(sec: fx.Secao, positivo: bool, fct_mpa: float) -> float:
    """Mr = α·fct·Ic/yt (kN·cm), com fct em MPa."""
    yt = sec.h - sec.y_cg if positivo else sec.y_cg
    return fator_forma(sec, positivo) * fct_mpa / 10.0 * sec.inercia / yt


# ---------------------------------------------------------------- dados da seção


@dataclass(frozen=True)
class Armadura:
    """Barras da seção para o estádio II: As no centroide (d), As′ em d′c, Ø das tracionadas, a
    profundidade, a partir da face tracionada, do eixo da camada tracionada mais interna e a
    altura útil d1 da camada tracionada mais afastada da linha neutra (a da barra mais
    tracionada, onde se toma σs da fissuração, D43; sem ela, d1 = d)."""

    as_t: float
    d: float
    as_c: float
    dc: float
    phi: float               # mm
    prof_max: float          # cm
    d_ext: float | None = None   # cm, d1 da camada mais afastada da LN

    @property
    def d1(self) -> float:
        return self.d if self.d_ext is None else self.d_ext


# ---------------------------------------------------------------- fissuração


@dataclass
class Fissuracao:
    m: float                 # kN·cm, combinação frequente (valor absoluto)
    fct: float               # MPa, fctk,inf
    alpha: float
    mr: float                # kN·cm
    e2: Estadio2 | None
    sigma_s: float           # kN/cm²
    h_tir: float             # cm
    bw: float
    acri: float              # cm²
    rho_r: float
    phi: float               # mm
    eta1: float
    es: float                # kN/cm²
    fctm: float              # MPa
    wk1: float               # mm
    wk2: float               # mm
    wk_lim: float            # mm
    wk_maior: bool = True    # D-2250: a maior das duas expressões, como o TQS; False = a menor (17.3.3.2)

    @property
    def fissurada(self) -> bool:
        return self.m > self.mr

    @property
    def wk(self) -> float:
        if not self.fissurada:
            return 0.0
        return max(self.wk1, self.wk2) if self.wk_maior else min(self.wk1, self.wk2)

    @property
    def ok(self) -> bool:
        return self.wk <= self.wk_lim + 1e-9


def aberturas(phi: float, eta1: float, sigma_s: float, es: float, rho_r: float,
              fctm_mpa: float) -> tuple[float, float]:
    """wk1 e wk2 (mm) de 17.3.3.2, com Ø em mm e tensões em kN/cm²."""
    base = phi / (12.5 * eta1) * sigma_s / es
    return base * (4.0 / rho_r + 45.0), base * 3.0 * sigma_s / (fctm_mpa / 10.0)


def fissuracao(sec: fx.Secao, positivo: bool, arm: Armadura, m_freq: float, conc: fx.Concreto,
               ae: float, es: float, eta1: float, wk_lim: float, wk_maior: bool = True) -> Fissuracao:
    fct = 0.7 * conc.fctm
    mr = momento_fissuracao(sec, positivo, fct)
    m = abs(m_freq)
    e2 = estadio2(sec, positivo, ae, arm.as_t, arm.d, arm.as_c, arm.dc)
    # σsi de 17.3.3.2 vale no centro da barra considerada: a mais tracionada é a da camada
    # mais afastada da LN (d1), não o centroide de As (D43); a LN e III seguem com As em d
    sigma = ae * m * (arm.d1 - e2.x) / e2.i
    h_tir = min(arm.prof_max + 7.5 * arm.phi / 10.0, sec.h - e2.x)
    acri = sec.bw * h_tir
    rho = arm.as_t / acri
    wk1, wk2 = aberturas(arm.phi, eta1, sigma, es, rho, conc.fctm)
    return Fissuracao(m, fct, fator_forma(sec, positivo), mr, e2, sigma, h_tir, sec.bw, acri,
                      rho, arm.phi, eta1, es, conc.fctm, wk1, wk2, wk_lim, wk_maior)


# ---------------------------------------------------------------- flecha


@dataclass(frozen=True)
class TrechoApoio:
    """Trecho de momento negativo junto a um apoio para a rigidez ponderada (Figura 17.3)."""

    nome: str                # apoio (P2...)
    m: float                 # kN·cm, Mqp no apoio (valor absoluto)
    mr: float                # kN·cm
    i2: float                # cm⁴, estádio II com a armadura do apoio
    ic: float                # cm⁴
    ei: float                # kN·cm², (EI)eq do trecho
    comp: float              # cm, do apoio ao ponto de momento nulo (a1 ou a2)
    armadura: str            # texto das barras do apoio


@dataclass
class Flecha:
    m: float                 # kN·cm, quase permanente (valor absoluto)
    fctm: float              # MPa
    alpha: float
    mr: float                # kN·cm
    mod: Modulo
    e2: Estadio2
    ic: float                # cm⁴
    ei_eq: float             # kN·cm²
    ei_bruta: float          # kN·cm²
    esquema: str
    beta: float
    vao: float               # cm
    ai: float                # cm
    t0: float                # meses
    xi_t0: float
    rho_c: float             # ρ′ = As′/(bw·d)
    alpha_f: float
    lim_den: int
    lim: float               # cm
    beta_cargas: bool = False   # β da deformada das cargas da viga (D25)
    a0: float = 0.0             # cm, contraflecha informada
    ei_vao: float = 0.0         # kN·cm², (EI)eq do trecho positivo (= ei_eq sem ponderar)
    apoios: list[TrechoApoio] = field(default_factory=list)   # Figura 17.3

    @property
    def ponderada(self) -> bool:
        return bool(self.apoios)

    @property
    def a_vao(self) -> float:
        """av: trecho de momentos positivos (cm)."""
        return self.vao - sum(t.comp for t in self.apoios)

    @property
    def compensavel(self) -> bool:
        """A contraflecha compensa a flecha nos limites ℓ/250 e ℓ/350 (Tabela 13.3, nota b e
        Nota 4); o ℓ/500 é do deslocamento após a construção da parede e não é compensado."""
        return self.lim_den in (250, 350)

    @property
    def a_verif(self) -> float:
        """Flecha comparada ao limite: at − a0 quando a contraflecha compensa."""
        return self.at - self.a0 if self.compensavel else self.at

    @property
    def a0_max(self) -> float:
        """Contraflecha máxima: sozinha, não pode desviar o plano mais que ℓ/350 (nota b)."""
        return self.vao_lim / 350.0

    def avisos(self) -> list[str]:
        saida = []
        if self.a0 > self.a0_max + 1e-9:
            saida.append(f"A contraflecha a0 = {_br(self.a0)} cm passa da máxima ℓ/350 = "
                         f"{_br(self.a0_max)} cm (Tabela 13.3, nota b): reduza a contraflecha.")
        if self.compensavel and self.a0 > self.at + 1e-9:
            saida.append(f"A contraflecha a0 = {_br(self.a0)} cm passa da flecha total at = "
                         f"{_br(self.at)} cm: a viga fica {_br(self.a0 - self.at)} cm acima "
                         "da horizontal no longo prazo.")
        if self.a0 > 0 and not self.compensavel:
            saida.append("O limite ℓ/500 é do deslocamento após a construção da parede: a "
                         "contraflecha não entra nessa verificação.")
        return saida

    @property
    def fissurada(self) -> bool:
        return self.m > self.mr

    @property
    def delta_xi(self) -> float:
        return 2.0 - self.xi_t0

    @property
    def at(self) -> float:
        return self.ai * (1.0 + self.alpha_f)

    @property
    def vao_lim(self) -> float:
        """Vão do limite: o dobro do balanço (Tabela 13.3, nota 1)."""
        return 2.0 * self.vao if self.esquema == "balanco" else self.vao

    @property
    def ok(self) -> bool:
        return self.a_verif <= self.lim + 1e-9

    @property
    def contraflecha(self) -> tuple[float, float]:
        """Faixa sugerida para a contraflecha: ai ≤ a0 ≤ ai·(1 + αf/2) (Bastos, Eq. 84)."""
        return self.ai, self.ai * (1.0 + self.alpha_f / 2.0)

    @property
    def beta_txt(self) -> str:
        if self.beta_cargas:
            return f"{self.beta:.5f}".replace(".", ",") + ", da deformada das cargas"
        return BETA[self.esquema][1]


def _br(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def rigidez_equivalente(ecs_kncm2: float, ic: float, i2: float, mr: float, ma: float) -> float:
    """(EI)eq,t0 = Ecs·{(Mr/Ma)³·Ic + [1 − (Mr/Ma)³]·III} ≤ Ecs·Ic (17.3.2.1.1)."""
    if ma <= mr:
        return ecs_kncm2 * ic
    r3 = (mr / ma) ** 3
    return min(ecs_kncm2 * (r3 * ic + (1.0 - r3) * i2), ecs_kncm2 * ic)


def limite_flecha(vao_lim: float, den: int) -> float:
    teto = LIMITES_FLECHA[den][1]
    lim = vao_lim / den
    return min(lim, teto) if teto is not None else lim


def flecha(sec: fx.Secao, positivo: bool, arm: Armadura, m_qp: float, conc: fx.Concreto,
           mod: Modulo, es: float, esquema: str, vao: float, t0: float,
           lim_den: int, beta: float | None = None, a0: float = 0.0,
           apoios: list[TrechoApoio] | None = None) -> Flecha:
    """Flecha imediata pela rigidez equivalente e total com a fluência (17.3.2.1). Sem β, usa
    o da carga uniforme do tramo; com as cargas da viga, β vem da deformada (D25). Com os
    trechos negativos dos apoios, (EI)eq é a média ponderada da Figura 17.3 (D38)."""
    if vao <= 0:
        raise fx.ErroEntrada("Informe o vão ℓ para calcular a flecha.")
    if t0 <= 0 or t0 >= T_FINAL:
        raise fx.ErroEntrada("A idade t0 de aplicação da carga de longa duração deve ficar "
                             "entre 0 e 70 meses.")
    ecs = mod.ecs / 10.0
    ae = es / ecs
    mr = momento_fissuracao(sec, positivo, conc.fctm)
    m = abs(m_qp)
    e2 = estadio2(sec, positivo, ae, arm.as_t, arm.d, arm.as_c, arm.dc)
    ic = sec.inercia
    ei_vao = rigidez_equivalente(ecs, ic, e2.i, mr, m)
    apoios = list(apoios or [])
    ei = ei_vao
    if apoios:
        av = vao - sum(t.comp for t in apoios)
        if av <= 0:
            raise fx.ErroEntrada("Os trechos negativos dos apoios cobrem todo o vão: a rigidez "
                                 "ponderada da Figura 17.3 não se aplica.")
        ei = (sum(t.ei * t.comp for t in apoios) + ei_vao * av) / vao
    das_cargas = beta is not None
    beta = BETA[esquema][0] if beta is None else beta
    ai = beta * m * vao ** 2 / ei
    x0 = xi(t0)
    rho_c = arm.as_c / (sec.bw * arm.d)
    alpha_f = (2.0 - x0) / (1.0 + 50.0 * rho_c)
    vao_lim = 2.0 * vao if esquema == "balanco" else vao
    return Flecha(m, conc.fctm, fator_forma(sec, positivo), mr, mod, e2, ic, ei, ecs * ic,
                  esquema, beta, vao, ai, t0, x0, rho_c, alpha_f, lim_den,
                  limite_flecha(vao_lim, lim_den), das_cargas, max(a0, 0.0), ei_vao, apoios)


# frequência crítica para vibrações verticais pela ação de pessoas (Tabela 23.1), Hz
FREQ_CRITICA = {
    "academia": (8.0, "Ginásio de esportes e academias de ginástica"),
    "danca": (7.0, "Salas de dança ou de concerto sem cadeiras fixas"),
    "passarela": (4.5, "Passarelas de pedestres ou ciclistas"),
    "escritorio": (4.0, "Escritórios"),
    "concerto": (3.5, "Salas de concerto com cadeiras fixas"),
}


@dataclass
class Vibracao:
    """Estado-limite de vibrações excessivas (23.3): fn > 1,2·fcrit."""
    caso: str
    f_crit: float            # Hz
    flecha: Flecha           # imediata com a combinação frequente (massas de 11.8.3.1)
    f: float                 # Hz, primeira frequência natural (Rayleigh)
    alternada: bool          # a forma com o sentido alternado nos tramos governou

    @property
    def f_min(self) -> float:
        """23.3: f > 1,2·fcrit; com a Emenda 1:2026, nunca abaixo de 3 Hz."""
        return max(1.2 * self.f_crit, 3.0)

    @property
    def ok(self) -> bool:
        return self.f > 1.2 * self.f_crit and self.f >= 3.0


def flecha_aplicavel(esquema: str, positivo: bool) -> str | None:
    """None se o sinal do momento combina com o esquema; senão, o motivo (D23)."""
    if esquema == "balanco" and positivo:
        return ("No balanço a flecha usa o momento negativo do engaste: informe Mk negativo "
                "(face superior tracionada).")
    if esquema != "balanco" and not positivo:
        return ("A flecha usa o momento positivo do vão: com Mk negativo (seção de apoio) só a "
                "fissuração é verificada. Para a flecha, calcule a seção do meio do vão ou "
                "escolha o tramo em balanço.")
    return None
