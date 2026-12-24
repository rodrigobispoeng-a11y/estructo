"""Pontas da viga pré-moldada (PRE.16c, D-2821): dente Gerber e apoio sem recorte (NBR 9062:2017, 7.3 a 7.5). Sem Qt.

Vd = reação de cálculo da peça × γn; Hd = fração de Vd (7.3.9). fyd ≤ 435 MPa em toda a armadura das pontas.

Dente (7.4), com d a altura útil do dente e `a` da reação ao meio dos estribos de suspensão (D-2821):
- tirante: As,v + Hd/fyd, com As,v = 0,8·Vd/(1,4·fyd) para a/d ≤ 0,5 e (0,1 + a/d)·Vd/fyd até a/d = 1; mínimo
  0,04·(fck/fyk)·b·d;
- costura em laços horizontais, nos 2/3·d junto do tirante: 0,5·As,v ou 0,4·As,v; mínimo 0,15·b por metro;
- biela: τwd = Vd/(b·d) ≤ 3,0 + 0,9·ρ·fyd ≤ mín[0,27·(1 − fck/250)·fcd; 8 MPa], ou 0,18·0,85·fcd/√(0,9² + (a/d)²)
  (carga indireta; El Debs, Concreto Pré-Moldado: biela de 0,2·d com braço 0,9·d);
- estribos do dente: 0,15 % de b·h; suspensão: Vd/fyd em estribos fechados, em até dviga/4 da face do dente;
- laços na ponta de baixo da viga: o que as barras de baixo não ancoram de (aℓ/d)·Vd nesse trecho.
Apoio sem recorte (7.5): tirante (Vd/1,2 + Hd)/fyd; costuras horizontal e vertical, cada uma, Vd/(8·fyd).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc

FYD_MAX, FYK = 435.0, 500.0
MU = 1.4                                            # concreto monolítico
INDIRETA = 0.85
BITOLAS_TIRANTE = (10.0, 12.5, 16.0, 20.0, 25.0)
BITOLAS_LACO = (5.0, 6.3, 8.0, 10.0, 12.5)
BITOLAS_ESTRIBO = (5.0, 6.3, 8.0, 10.0, 12.5)
CAMADAS_TIRANTE = 3
S_LACO_MIN, S_LACO_MAX = 0.05, 0.10                 # m, entre laços de costura
S_SUSPENSAO_MIN = 0.04                              # m, entre estribos de suspensão
LIVRE_ENTRE_CAMADAS = 0.02                          # m, NBR 6118, 18.3.2.2
PONTA = 0.20                                        # m, trecho da costura vertical no apoio sem recorte
MINIMO_VERTICAIS = 3


class PontaNaoAtende(ValueError):
    """A ponta não fecha com esta seção; a mensagem diz por quê."""


def area(phi: float) -> float:
    """cm² de uma barra (mm)."""
    return math.pi * phi ** 2 / 400.0


def aco_da(phi: float) -> str:
    return "CA-60" if phi < 6.0 else "CA-50"


@dataclass(frozen=True)
class Laco:
    """Laços horizontais em U, abertos para o meio da viga: uma camada cada."""
    camadas: int
    phi: float
    perna_cm: int                   # medida externa, da curva à ponta
    largura_cm: int                 # medida externa, entre as pernas
    y: tuple[float, ...]            # m, altura de cada camada a partir do fundo da viga

    @property
    def area(self) -> float:
        return 2 * self.camadas * area(self.phi)

    @property
    def comprimento_cm(self) -> int:
        return 2 * self.perna_cm + self.largura_cm


@dataclass(frozen=True)
class Verticais:
    """Estribos fechados de 2 ramos no trecho de `s0` a `s1` (m, da ponta da peça)."""
    quantidade: int
    phi: float
    s0: float
    s1: float

    @property
    def area(self) -> float:
        return 2 * self.quantidade * area(self.phi)

    @property
    def espacamento_cm(self) -> float:
        """Inteiro ou meio centímetro, para baixo."""
        return max(math.floor((self.s1 - self.s0) * 200.0 / max(self.quantidade, 1) + 1e-6) / 2.0, 0.5)


@dataclass(frozen=True)
class DadosPonta:
    reacao: float                     # kN, maior cortante de cálculo na ponta (reação), sem γn
    b: float                        # m, largura no dente
    b_viga: float                   # m, largura na região da suspensão ou do apoio
    h: float                        # m, altura da viga
    d_viga: float                   # m
    dente: tuple[float, float] | None = None        # (comprimento, altura desde o topo), m
    fck: float = 30.0
    cobrimento: float = 0.025
    estribo_mm: float = 5.0         # o estribo da viga, por fora dos laços
    gama_n: float = 1.2
    fracao_h: float = 0.165
    s_dente: float = 0.05           # m, espaçamento dos estribos do dente
    al_d: float = 0.5               # aℓ/d da viga junto do apoio
    barras: tuple[int, float] = (2, 16.0)           # (quantidade, φ mm) das barras de baixo que chegam à ponta
    da_aba: float = 0.0             # cm²/m, estribos que a laje na aba soma na zona da suspensão
    asw: float = 0.0                # cm²/m, estribos que o cortante no apoio pede (ponta sem recorte)


@dataclass(frozen=True)
class PontaArmada:
    dados: DadosPonta
    vd: float
    hd: float
    tirante: Laco
    costura: Laco
    suspensao: Verticais | None
    estribos: Verticais             # do dente ou, sem recorte, a costura vertical
    adicionais: Laco | None
    necessarias: dict = field(default_factory=dict)       # cm² de cada armadura
    a: float = 0.0
    d: float = 0.0
    tau_wd: float = 0.0             # MPa
    tau_wu: float = 0.0
    do_concreto: tuple[float, float] | None = None      # larguras reais, m, quando os laços ficam na largura da alma

    @property
    def larguras_dos_estribos(self) -> tuple[float, float]:
        """m, a largura do concreto no dente (ou no apoio) e na suspensão."""
        if self.do_concreto is not None:
            return self.do_concreto
        return (self.dados.b if self.com_dente else self.dados.b_viga), self.dados.b_viga

    @property
    def com_dente(self) -> bool:
        return self.dados.dente is not None

    @property
    def fim_dos_verticais(self) -> float:
        """m, da ponta da peça ao começo da primeira faixa de estribos da viga."""
        return self.suspensao.s1 if self.suspensao is not None else self.estribos.s1

    @property
    def alcance(self) -> float:
        """m, da ponta da peça ao fim do laço mais comprido."""
        c = self.dados.cobrimento
        do_corpo = (self.dados.dente[0] if self.dados.dente else 0.0) + c
        fins = [c + self.tirante.perna_cm / 100.0, c + self.costura.perna_cm / 100.0]
        return max(fins + ([do_corpo + self.adicionais.perna_cm / 100.0] if self.adicionais else []))


def _cima(v_m: float) -> int:
    return math.ceil(v_m * 100.0 - 1e-6)


def _largura_do_laco(b: float, d: DadosPonta) -> int:
    largura = math.floor((b - 2 * d.cobrimento - 2 * d.estribo_mm / 1000.0) * 100.0 + 1e-6)
    if largura < 5:
        raise PontaNaoAtende("a largura da ponta não comporta os laços")
    return largura


def _lb(fck: float, phi: float, boa: bool) -> float:
    return anc.lb(fck, phi, aco_da(phi), boa) / 1000.0


def _costura(necessaria: float, faixa: float, menor: float, s_max: float) -> tuple[int, float, float]:
    """(camadas, φ, espaçamento m): a menor bitola que cabe na faixa com os laços a 5 cm ou mais, até 1/15 da menor
    dimensão."""
    for phi in BITOLAS_LACO:
        if phi / 1000.0 > menor / 15.0 + 1e-9:
            break
        n = max(math.ceil(necessaria / (2 * area(phi)) - 1e-9), math.ceil(faixa / s_max - 1e-9), 1)
        if faixa / n >= S_LACO_MIN - 1e-9 or n == 1:
            return n, phi, faixa / n
    raise PontaNaoAtende("a costura horizontal não cabe na ponta")


def _verticais(necessaria: float, s0: float, s1: float, s: float, minimo: int = 1) -> Verticais:
    """A menor bitola com a quantidade do espaçamento `s`; se nenhuma basta, mais estribos, a 4 cm ou mais."""
    n = max(math.ceil((s1 - s0) / s - 1e-6), minimo)
    for quantos in range(n, max(n, math.floor((s1 - s0) / S_SUSPENSAO_MIN + 1e-6)) + 1):
        for phi in BITOLAS_ESTRIBO:
            if 2 * quantos * area(phi) >= necessaria - 1e-9:
                return Verticais(quantos, phi, s0, s1)
    raise PontaNaoAtende("os estribos da ponta não cabem")


def _suspensao(necessaria: float, s0: float, s1: float) -> Verticais:
    """A menor bitola que cabe, com os estribos a 4 cm ou mais."""
    cabem = math.floor((s1 - s0) / S_SUSPENSAO_MIN + 1e-6) + 1
    for phi in BITOLAS_ESTRIBO:
        n = max(math.ceil(necessaria / (2 * area(phi)) - 1e-9), 2)
        if n <= cabem:
            return Verticais(n, phi, s0, s1)
    raise PontaNaoAtende("a suspensão não cabe em um quarto da altura da viga")


def dimensionar(d: DadosPonta) -> PontaArmada:
    return _dente(d) if d.dente is not None else _reta(d)


# --- dente ------------------------------------------------------------------------------------------
def _dente(d: DadosPonta) -> PontaArmada:
    comprimento, altura = d.dente
    fyd = min(FYK / anc.GAMA_S, FYD_MAX)
    vd, hd = d.gama_n * d.reacao, d.gama_n * d.fracao_h * d.reacao
    para_cm2 = 10.0 / fyd                           # kN / MPa → cm²
    zona = d.d_viga / 4.0
    menor = min(d.b, altura)
    fundo = d.h - altura
    as_s = vd * para_cm2 + d.da_aba * zona
    suspensao = _suspensao(as_s, comprimento, comprimento + zona)
    a = comprimento / 2.0 + d.cobrimento + zona / 2.0
    opcoes, motivo = [], "o tirante do dente não cabe"
    for camadas in range(1, CAMADAS_TIRANTE + 1):
        for phi in BITOLAS_TIRANTE:
            if phi / 1000.0 > menor / 8.0 + 1e-9:                        # 7.3.3: alça até 1/8 da menor dimensão
                continue
            passo = phi / 1000.0 + max(LIVRE_ENTRE_CAMADAS, phi / 1000.0)
            util = altura - d.cobrimento - d.estribo_mm / 1000.0 - phi / 2000.0 - passo * (camadas - 1) / 2.0
            if util < altura / 2.0:
                continue
            razao = a / util
            if razao > 1.0 + 1e-9:
                motivo = f"dente com a/d = {razao:.2f}, maior que 1: aumente a altura dele ou reduza o comprimento"
                continue
            curto = razao > 0.5 + 1e-9
            as_v = (0.1 + razao if curto else 0.8 / MU) * vd * para_cm2
            preciso = max(as_v + hd * para_cm2, 0.04 * d.fck / FYK * d.b * util * 1e4)
            if 2 * camadas * area(phi) >= preciso - 1e-9:
                opcoes.append((2 * camadas * area(phi), camadas, phi, util, razao, curto, as_v, preciso))
    if not opcoes:
        raise PontaNaoAtende(motivo)
    adotada, camadas, phi, util, razao, curto, as_v, preciso = min(opcoes)
    tau_wd = vd / (d.b * util) / 1000.0
    fcd = d.fck / anc.GAMA_C
    if curto:
        tau_wu = 0.18 * INDIRETA * fcd / math.hypot(0.9, razao)
    else:
        rho = adotada * 1e-4 / (d.b * util)
        tau_wu = min(3.0 + 0.9 * rho * fyd, 0.27 * (1.0 - d.fck / 250.0) * fcd, 8.0)
    if tau_wd > tau_wu * (1.0 + 1e-9):
        raise PontaNaoAtende(f"biela do dente: {tau_wd:.2f} MPa, maior que {tau_wu:.2f} MPa: aumente a largura ou a altura")
    passo = phi / 1000.0 + max(LIVRE_ENTRE_CAMADAS, phi / 1000.0)
    y0 = fundo + d.cobrimento + d.estribo_mm / 1000.0 + phi / 2000.0
    # o tirante passa (dviga − ddente) da face do dente e daí ancora, em má aderência (7.4)
    tirante = Laco(camadas, phi, _cima(comprimento - d.cobrimento + (d.d_viga - util) + _lb(d.fck, phi, False)),
                   _largura_do_laco(d.b, d), tuple(y0 + passo * k for k in range(camadas)))
    faixa = 2.0 * util / 3.0
    as_c = max((0.4 if curto else 0.5) * as_v, 0.15 * d.b * 100.0 * faixa)
    n, phi_c, s = _costura(as_c, faixa, menor, min(S_LACO_MAX, a))
    costura = Laco(n, phi_c, _cima(comprimento - d.cobrimento + 1.5 * _lb(d.fck, phi_c, False)), _largura_do_laco(d.b, d),
                   tuple(tirante.y[-1] + s * (k + 1) for k in range(n)))
    as_e = 0.0015 * d.b * altura * 1e4
    estribos = _verticais(as_e, 0.0, comprimento, d.s_dente)
    adicionais, as_a = _adicionais(d, vd * para_cm2, zona, fundo)
    return PontaArmada(d, vd, hd, tirante, costura, suspensao, estribos, adicionais,
                       {"tirante": preciso, "costura": as_c, "suspensao": as_s, "estribos": as_e, "adicionais": as_a},
                       a, util, tau_wd, tau_wu)


def _adicionais(d: DadosPonta, as_vd: float, zona: float, fundo: float) -> tuple[Laco, float]:
    """Laços na ponta de baixo da viga: a parte de (aℓ/d)·Vd que as barras de baixo não ancoram na largura da suspensão
    (com o gancho, α = 0,7), no mínimo dois."""
    n, phi = d.barras
    ancorada = n * area(phi) * min((zona - d.cobrimento) / (0.7 * _lb(d.fck, phi, True)), 1.0)
    falta = max(max(d.al_d, 0.5) * as_vd - ancorada, 0.0)
    altura = min(fundo - 2.0 * d.cobrimento, d.h / 3.0)
    if altura < 0.03:
        raise PontaNaoAtende("o rebaixo do dente é menor que os cobrimentos da viga embaixo dele")
    menor = min(d.b_viga, fundo)
    cabem = max(math.floor(altura / 0.04 + 1e-6), 1)
    for phi_l in BITOLAS_LACO:
        k = max(math.ceil(falta / (2 * area(phi_l)) - 1e-9), min(2, cabem))
        if k <= cabem and phi_l / 1000.0 <= menor / 8.0 + 1e-9:
            y0 = d.cobrimento + (d.estribo_mm + phi + phi_l / 2.0) / 1000.0
            passo = min(altura / k, 0.075)
            perna = _cima(max(1.5 * _lb(d.fck, phi_l, True), zona + _lb(d.fck, phi_l, True)) - d.cobrimento)
            return Laco(k, phi_l, perna, _largura_do_laco(d.b_viga, d), tuple(y0 + passo * i for i in range(k))), falta
    raise PontaNaoAtende("os laços da ponta de baixo não cabem no rebaixo do dente")


# --- apoio sem recorte --------------------------------------------------------------------------------
def _reta(d: DadosPonta) -> PontaArmada:
    fyd = min(FYK / anc.GAMA_S, FYD_MAX)
    vd, hd = d.gama_n * d.reacao, d.gama_n * d.fracao_h * d.reacao
    para_cm2 = 10.0 / fyd
    preciso, as_c = (vd / 1.2 + hd) * para_cm2, vd / 8.0 * para_cm2
    menor = min(d.b_viga, d.h)
    opcoes = [(2 * k * area(phi), k, phi) for k in range(1, CAMADAS_TIRANTE + 1) for phi in BITOLAS_TIRANTE
              if phi / 1000.0 <= menor / 8.0 + 1e-9 and 2 * k * area(phi) >= preciso - 1e-9]
    if not opcoes:
        raise PontaNaoAtende("o tirante do apoio não cabe na largura da viga")
    _a, camadas, phi = min(opcoes)
    passo = phi / 1000.0 + max(LIVRE_ENTRE_CAMADAS, phi / 1000.0)
    n_b, phi_b = d.barras
    y0 = d.cobrimento + (d.estribo_mm + phi_b + phi / 2.0) / 1000.0        # acima das barras de baixo
    largura = _largura_do_laco(d.b_viga, d)
    tirante = Laco(camadas, phi, _cima(PONTA - d.cobrimento + d.d_viga + _lb(d.fck, phi, True)), largura,
                   tuple(y0 + passo * k for k in range(camadas)))
    faixa = 2.0 * d.d_viga / 3.0
    n = max(3, math.ceil(faixa / 0.20 - 1e-9))
    for phi_c in BITOLAS_LACO:
        if 2 * n * area(phi_c) >= as_c - 1e-9:
            break
    else:
        raise PontaNaoAtende("a costura horizontal do apoio não cabe")
    costura = Laco(n, phi_c, _cima(PONTA - d.cobrimento + 1.5 * _lb(d.fck, phi_c, False)), largura,
                   tuple(tirante.y[-1] + faixa / n * (k + 1) for k in range(n)))
    as_e = max(as_c, d.asw * PONTA)                 # a costura vertical não dispensa os estribos do cortante
    estribos = _verticais(as_e, 0.0, PONTA, PONTA / MINIMO_VERTICAIS, MINIMO_VERTICAIS)
    return PontaArmada(d, vd, hd, tirante, costura, None, estribos, None,
                       {"tirante": preciso, "costura": as_c, "estribos": as_e}, 0.0, d.d_viga)
