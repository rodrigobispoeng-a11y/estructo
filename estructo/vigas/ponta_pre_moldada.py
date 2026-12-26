"""Pontas da viga pré-moldada (PRE.16c, D-2821): dente Gerber e apoio sem recorte (NBR 9062:2017, 7.3 a 7.5). Sem Qt.

Vd = reação de cálculo da peça × γn; Hd = fração de Vd (7.3.9). fyd ≤ 435 MPa em toda a armadura das pontas.

Regra adotada (PRE.16e, D-2823; a dos programas de mercado, deduzida de 399 pontas detalhadas):
- tirante: (0,8/1,4·Vd + Hd)/fyd, qualquer que seja a/d até 1; mínimo 0,04·(fck/fyk)·b·d;
- grampos na ponta de baixo e estribos do dente: 0,25 do tirante cada; suspensão: Vd/fyd em dviga/4;
- costura: (0,8/1,4)/3 da suspensão; no dente fica a da norma, abaixo, que é maior;
- sem recorte: a mesma regra, com 25 cm no lugar do comprimento do dente, e a suspensão depois deles; se ela não cabe em
  dviga/4, a ponta sai pela norma (7.5), que não a pede;
- laços: tirante = comprimento + diferença de altura + lb; costura = comprimento + 1,5·lb; grampos = 1,5·lb.
A biela é sempre a da norma. Com a/d > 0,5 e na ponta sem recorte a norma pede mais tirante: `tirante_norma` guarda o valor
e `pela_norma` dimensiona com ela, como segue.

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
from dataclasses import dataclass, field, replace

from estructo.concreto import ancoragem as anc
from estructo.desenho.barra import pino_minimo
from estructo.vigas import peca_etapas as pe

FYD_MAX, FYK = 435.0, 500.0
MU = 1.4                                            # concreto monolítico
INDIRETA = 0.85
BITOLAS_TIRANTE = (10.0, 12.5, 16.0, 20.0, 25.0)
TIRANTE_ADOTADO = BITOLAS_TIRANTE[1:]                # na regra adotada (D-2823)
BITOLAS_LACO = (5.0, 6.3, 8.0, 10.0, 12.5)
BITOLAS_ESTRIBO = (5.0, 6.3, 8.0, 10.0, 12.5)
CAMADAS_TIRANTE = 3
S_LACO_MIN, S_LACO_MAX = 0.05, 0.10                 # m, entre laços de costura
S_LACO = 0.065                                      # m, o mesmo na regra adotada (D-2823)
S_SUSPENSAO = 0.05                                  # m, espaçamento usual da suspensão na regra adotada
FRACAO_DO_TIRANTE = 0.25                            # grampos e estribos da ponta
PONTA_ADOTADA = 0.25                                # m, trecho da ponta sem recorte na regra adotada
S_SUSPENSAO_MIN = 0.04                              # m, entre estribos de suspensão
LIVRE_ENTRE_CAMADAS = 0.02                          # m, NBR 6118, 18.3.2.2
PONTA = 0.20                                        # m, trecho da costura vertical no apoio sem recorte, pela norma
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
    nas_duas_pontas: bool = False   # com estribo no começo e no fim do trecho (suspensão)

    @property
    def area(self) -> float:
        return 2 * self.quantidade * area(self.phi)

    @property
    def espacamento_cm(self) -> float:
        """Inteiro ou meio centímetro, para baixo."""
        return max(math.floor((self.s1 - self.s0) * 200.0 / max(self.quantidade - self.nas_duas_pontas, 1) + 1e-6) / 2.0, 0.5)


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
    estribo_mm: float = 5.0         # o estribo mais grosso que passa por fora dos laços e das barras da viga
    gama_n: float = 1.2
    fracao_h: float = 0.20
    s_dente: float = 0.05           # m, espaçamento dos estribos do dente
    al_d: float = 0.5               # aℓ/d da viga junto do apoio
    barras: tuple[int, float] = (2, 16.0)           # (quantidade, φ mm) das barras de baixo que chegam à ponta
    da_aba: float = 0.0             # cm²/m, estribos que a laje na aba soma na zona da suspensão
    asw: float = 0.0                # cm²/m, estribos que o cortante no apoio pede (ponta sem recorte)
    pela_norma: bool = False        # tirante, costuras e comprimentos pela NBR 9062, 7.3 a 7.5
    da_junta: float = 0.0           # cm²/m, estribos que a ligação com a capa pede (já dentro de `asw`; no dente, à parte)
    capa_sem_costura: float | None = None           # m, a altura da capa quando o estribo leva o cortante todo (NBR 9062, 6.3.5)
    estribo_do_dente: float = 5.0   # mm, o que passa por baixo do tirante no dente (`dimensionar` o acerta com o adotado)
    barras_de_cima: float = 0.0     # m, do topo da viga à face de baixo das barras de cima, por baixo das quais passa a costura

    def abaixo_do_topo(self, y: float) -> float:
        """m livres entre a altura `y` e o estribo ou as barras de cima (D-3623)."""
        return self.h - max(self.cobrimento + self.estribo_mm / 1000.0, self.barras_de_cima) - y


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


def pino_do_laco(x: Laco) -> float:
    """mm, o menor pino de dobra da bitola (NBR 6118, tabela 9.1)."""
    return pino_minimo(x.phi, "60A" if x.phi < 6.0 else "50A", "longitudinal") or 0.0


def largura_da_dobra(x: Laco) -> int | None:
    """cm, a largura que o laço pede para dobrar com o pino mínimo, quando a dele é menor."""
    preciso = pino_do_laco(x) + 2 * x.phi
    return math.ceil(preciso / 10.0 - 1e-9) if 10 * x.largura_cm < preciso - 1e-9 else None


def _cima(v_m: float) -> int:
    return math.ceil(v_m * 100.0 - 1e-6)


def _largura_do_laco(b: float, d: DadosPonta) -> int:
    largura = math.floor((b - 2 * d.cobrimento - 2 * d.estribo_mm / 1000.0) * 100.0 + 1e-6)
    if largura < 5:
        raise PontaNaoAtende("a largura da ponta não comporta os laços")
    return largura


def _lb(fck: float, phi: float, boa: bool) -> float:
    return anc.lb(fck, phi, aco_da(phi), boa) / 1000.0


def _costura(necessaria: float, inteira: float, menor: float, s_max: float, livre: float, usual: float | None = None) -> tuple[int, float, float]:
    """(camadas, φ, espaçamento m): a menor bitola que cabe na faixa com os laços a 5 cm ou mais, até 1/15 da menor
    dimensão. `livre`: m do tirante ao que há em cima; na ponta baixa a faixa acaba ali (D-3623). `usual`: espaçamento preferido, sem
    deixar os laços a menos de 5 cm."""
    for phi in BITOLAS_LACO:
        if phi / 1000.0 > menor / 15.0 + 1e-9:
            break
        faixa = min(inteira, livre - phi / 2000.0)
        if faixa < min(inteira, S_LACO_MIN) - 1e-9:
            break
        camadas = max(math.ceil(faixa / s_max - 1e-9), 1)
        if usual:
            camadas = max(camadas, min(math.ceil(faixa / usual - 1e-9), math.floor(faixa / S_LACO_MIN + 1e-9)))
        n = max(math.ceil(necessaria / (2 * area(phi)) - 1e-9), camadas)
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


def _suspensao(necessaria: float, s0: float, s1: float, usual: float | None = None) -> Verticais:
    """A menor bitola que cabe, com os estribos a 4 cm ou mais e, com `usual`, até esse espaçamento."""
    cabem = math.floor((s1 - s0) / S_SUSPENSAO_MIN + 1e-6) + 1
    minimo = min(math.floor((s1 - s0) / usual + 1e-6) + 1, cabem) if usual else 2
    for phi in BITOLAS_ESTRIBO:
        n = max(math.ceil(necessaria / (2 * area(phi)) - 1e-9), minimo, 2)
        if n <= cabem:
            return Verticais(n, phi, s0, s1, True)
    raise PontaNaoAtende("a suspensão não cabe em um quarto da altura da viga")


def dimensionar(d: DadosPonta) -> PontaArmada:
    if d.dente is not None:
        while True:                             # o tirante do dente assenta no estribo dele, e não no da suspensão, que desce até o fundo (D-3623)
            p = _dente(d)
            if p.estribos.phi <= d.estribo_do_dente + 1e-9:
                return p
            d = replace(d, estribo_do_dente=p.estribos.phi)
    return _reta(d) if d.pela_norma else _sem_recorte(d)


# --- dente ------------------------------------------------------------------------------------------
def _dente(d: DadosPonta) -> PontaArmada:
    comprimento, altura = d.dente
    fyd = min(FYK / anc.GAMA_S, FYD_MAX)
    vd, hd = d.gama_n * d.reacao, d.gama_n * d.fracao_h * d.reacao
    para_cm2 = 10.0 / fyd                           # kN / MPa → cm²
    zona = d.d_viga / 4.0
    menor = min(d.b, altura)
    fundo = d.h - altura
    as_s = max(vd * para_cm2 + d.da_aba * zona, d.da_junta * zona)
    suspensao = _suspensao(as_s, comprimento, comprimento + zona, None if d.pela_norma else S_SUSPENSAO)
    a = comprimento / 2.0 + d.cobrimento + zona / 2.0
    opcoes, motivo = [], "o tirante do dente não cabe"
    for camadas in range(1, CAMADAS_TIRANTE + 1):
        for phi in BITOLAS_TIRANTE if d.pela_norma else TIRANTE_ADOTADO:
            if phi / 1000.0 > menor / 8.0 + 1e-9:                        # 7.3.3: alça até 1/8 da menor dimensão
                continue
            passo = phi / 1000.0 + max(LIVRE_ENTRE_CAMADAS, phi / 1000.0)
            util = altura - d.cobrimento - d.estribo_do_dente / 1000.0 - phi / 2000.0 - passo * (camadas - 1) / 2.0
            if util < altura / 2.0:
                continue
            razao = a / util
            if razao > 1.0 + 1e-9:
                motivo = f"dente com a/d = {razao:.2f}, maior que 1: aumente a altura dele ou reduza o comprimento"
                continue
            curto = razao > 0.5 + 1e-9
            minimo = 0.04 * d.fck / FYK * d.b * util * 1e4
            as_v = (0.1 + razao if curto else 0.8 / MU) * vd * para_cm2
            preciso = max((as_v if d.pela_norma else 0.8 / MU * vd * para_cm2) + hd * para_cm2, minimo)
            if 2 * camadas * area(phi) >= preciso - 1e-9:
                opcoes.append((2 * camadas * area(phi), camadas, phi, util, razao, curto, as_v, preciso,
                               max(as_v + hd * para_cm2, minimo)))
    if not opcoes:
        raise PontaNaoAtende(motivo)
    opcoes.sort()
    if not d.pela_norma:                            # a mais leve que também passa na biela; senão, a mais leve e a recusa abaixo
        opcoes = [o for o in opcoes if not _biela_rompe(*_biela(d, vd, *o))] or opcoes
    adotada, camadas, phi, util, razao, curto, as_v, preciso, na_norma = opcoes[0]
    tau_wd, tau_wu = _biela(d, vd, *opcoes[0])
    if _biela_rompe(tau_wd, tau_wu):
        raise PontaNaoAtende(f"biela do dente: {tau_wd:.2f} MPa, maior que {tau_wu:.2f} MPa: aumente a largura ou a altura")
    passo = phi / 1000.0 + max(LIVRE_ENTRE_CAMADAS, phi / 1000.0)
    y0 = fundo + d.cobrimento + d.estribo_do_dente / 1000.0 + phi / 2000.0
    # o tirante passa (dviga − ddente) da face do dente e daí ancora, em má aderência (7.4)
    perna = (comprimento - d.cobrimento + (d.d_viga - util) if d.pela_norma else comprimento + fundo) + _lb(d.fck, phi, False)
    tirante = Laco(camadas, phi, _cima(perna), _largura_do_laco(d.b, d), tuple(y0 + passo * k for k in range(camadas)))
    faixa = 2.0 * util / 3.0
    as_c = max((0.4 if curto else 0.5) * as_v, 0.15 * d.b * 100.0 * faixa)
    n, phi_c, s = _costura(as_c, faixa, menor, min(S_LACO_MAX, a), d.abaixo_do_topo(tirante.y[-1]), None if d.pela_norma else S_LACO)
    costura = Laco(n, phi_c, _cima(comprimento - (d.cobrimento if d.pela_norma else 0.0) + 1.5 * _lb(d.fck, phi_c, False)),
                   _largura_do_laco(d.b, d), tuple(tirante.y[-1] + s * (k + 1) for k in range(n)))
    as_e = 0.0015 * d.b * altura * 1e4
    grampos = 0.0
    if not d.pela_norma:
        grampos = FRACAO_DO_TIRANTE * preciso
        as_e = max(as_e, grampos)
    as_e = max(as_e, d.da_junta * comprimento)
    if d.capa_sem_costura is not None:                       # D-3347: no dente, com a altura útil dele e a da capa
        as_e = max(as_e, pe.estribo_inteiro(d.reacao, util + d.capa_sem_costura) * comprimento)
    estribos = _verticais(as_e, 0.0, comprimento, d.s_dente, 1 if d.pela_norma else MINIMO_VERTICAIS)
    adicionais, as_a = _adicionais(d, vd * para_cm2, zona, fundo, grampos)
    return PontaArmada(d, vd, hd, tirante, costura, suspensao, estribos, adicionais,
                       {"tirante": preciso, "tirante_norma": na_norma, "costura": as_c, "suspensao": as_s, "estribos": as_e,
                        "adicionais": as_a},
                       a, util, tau_wd, tau_wu)


def _biela(d: DadosPonta, vd: float, adotada: float, _camadas, _phi, util: float, razao: float, curto: bool,
           *_resto) -> tuple[float, float]:
    """(τwd, τwu) MPa, com a altura útil da opção de tirante."""
    fcd = d.fck / anc.GAMA_C
    if curto:
        tau_wu = 0.18 * INDIRETA * fcd / math.hypot(0.9, razao)
    else:
        rho = adotada * 1e-4 / (d.b * util)
        tau_wu = min(3.0 + 0.9 * rho * min(FYK / anc.GAMA_S, FYD_MAX), 0.27 * (1.0 - d.fck / 250.0) * fcd, 8.0)
    return vd / (d.b * util) / 1000.0, tau_wu


def _biela_rompe(tau_wd: float, tau_wu: float) -> bool:
    return tau_wd > tau_wu * (1.0 + 1e-9)


def _adicionais(d: DadosPonta, as_vd: float, zona: float, fundo: float, grampos: float) -> tuple[Laco, float]:
    """Laços na ponta de baixo da viga: a parte de (aℓ/d)·Vd que as barras de baixo não ancoram na largura da suspensão
    (com o gancho, α = 0,7), no mínimo dois; na regra adotada, nunca menos que `grampos` (cm²)."""
    n, phi = d.barras
    ancorada = n * area(phi) * min((zona - d.cobrimento) / (0.7 * _lb(d.fck, phi, True)), 1.0)
    falta = max(max(d.al_d, 0.5) * as_vd - ancorada, 0.0)
    altura = min(fundo - 2.0 * d.cobrimento, d.h / 3.0)
    if altura < 0.03:
        raise PontaNaoAtende("o rebaixo do dente é menor que os cobrimentos da viga embaixo dele")
    menor = min(d.b_viga, fundo)
    cabem = max(math.floor(altura / 0.04 + 1e-6), 1)
    preciso = max(falta, grampos)
    minimo = min(2 if d.pela_norma else max(math.ceil(altura / S_LACO - 1e-9), 3), cabem)
    for phi_l in BITOLAS_LACO:
        k = max(math.ceil(preciso / (2 * area(phi_l)) - 1e-9), minimo)
        if k <= cabem and phi_l / 1000.0 <= menor / 8.0 + 1e-9:
            y0 = d.cobrimento + (d.estribo_mm + phi + phi_l / 2.0) / 1000.0
            passo = min(altura / k, 0.075)
            # quando completam a ancoragem das barras de baixo, passam da suspensão e daí ancoram
            ate = zona + _lb(d.fck, phi_l, True) - d.cobrimento if d.pela_norma or falta > 0.0 else 0.0
            perna = _cima(max(1.5 * _lb(d.fck, phi_l, d.pela_norma) - (d.cobrimento if d.pela_norma else 0.0), ate))
            return Laco(k, phi_l, perna, _largura_do_laco(d.b_viga, d), tuple(y0 + passo * i for i in range(k))), preciso
    raise PontaNaoAtende("os laços da ponta de baixo não cabem no rebaixo do dente")


# --- apoio sem recorte --------------------------------------------------------------------------------
def _tirante_do_apoio(d: DadosPonta, preciso: float, perna) -> Laco:
    """Os laços mais leves, acima das barras de baixo; `perna(φ)` em m."""
    menor = min(d.b_viga, d.h)
    opcoes = [(2 * k * area(phi), k, phi) for k in range(1, CAMADAS_TIRANTE + 1)
              for phi in (BITOLAS_TIRANTE if d.pela_norma else TIRANTE_ADOTADO)
              if phi / 1000.0 <= menor / 8.0 + 1e-9 and 2 * k * area(phi) >= preciso - 1e-9]
    if not opcoes:
        raise PontaNaoAtende("o tirante do apoio não cabe na largura da viga")
    _a, camadas, phi = min(opcoes)
    passo = phi / 1000.0 + max(LIVRE_ENTRE_CAMADAS, phi / 1000.0)
    y0 = d.cobrimento + (d.estribo_mm + d.barras[1] + phi / 2.0) / 1000.0
    return Laco(camadas, phi, _cima(perna(phi)), _largura_do_laco(d.b_viga, d), tuple(y0 + passo * k for k in range(camadas)))


def _reta(d: DadosPonta) -> PontaArmada:
    """Pela norma (7.5)."""
    fyd = min(FYK / anc.GAMA_S, FYD_MAX)
    vd, hd = d.gama_n * d.reacao, d.gama_n * d.fracao_h * d.reacao
    para_cm2 = 10.0 / fyd
    preciso, as_c = (vd / 1.2 + hd) * para_cm2, vd / 8.0 * para_cm2
    tirante = _tirante_do_apoio(d, preciso, lambda phi: PONTA - d.cobrimento + d.d_viga + _lb(d.fck, phi, True))
    largura = tirante.largura_cm
    faixa = 2.0 * d.d_viga / 3.0
    n = max(3, math.ceil(faixa / 0.20 - 1e-9))
    for phi_c in BITOLAS_LACO:
        if 2 * n * area(phi_c) >= as_c - 1e-9:
            break
    else:
        raise PontaNaoAtende("a costura horizontal do apoio não cabe")
    faixa = min(faixa, d.abaixo_do_topo(tirante.y[-1]) - phi_c / 2000.0)
    if faixa / n < S_LACO_MIN - 1e-9:
        raise PontaNaoAtende("a costura horizontal do apoio não cabe na altura da viga")
    costura = Laco(n, phi_c, _cima(PONTA - d.cobrimento + 1.5 * _lb(d.fck, phi_c, False)), largura,
                   tuple(tirante.y[-1] + faixa / n * (k + 1) for k in range(n)))
    as_e = max(as_c, d.asw * PONTA)                 # a costura vertical não dispensa os estribos do cortante
    estribos = _verticais(as_e, 0.0, PONTA, PONTA / MINIMO_VERTICAIS, MINIMO_VERTICAIS)
    return PontaArmada(d, vd, hd, tirante, costura, None, estribos, None,
                       {"tirante": preciso, "tirante_norma": preciso, "costura": as_c, "estribos": as_e}, 0.0, d.d_viga)


def _sem_recorte(d: DadosPonta) -> PontaArmada:
    """A regra adotada (D-2823) na ponta sem dente."""
    fyd = min(FYK / anc.GAMA_S, FYD_MAX)
    vd, hd = d.gama_n * d.reacao, d.gama_n * d.fracao_h * d.reacao
    para_cm2, zona = 10.0 / fyd, d.d_viga / 4.0
    minimo = 0.04 * d.fck / FYK * d.b_viga * d.d_viga * 1e4
    preciso = max((0.8 / MU * vd + hd) * para_cm2, minimo)
    tirante = _tirante_do_apoio(d, preciso, lambda phi: PONTA_ADOTADA + _lb(d.fck, phi, False))
    faixa = 2.0 * d.d_viga / 3.0
    as_c = 0.8 / MU / 3.0 * vd * para_cm2                      # maior que o Vd/8 do 7.5
    n, phi_c, s = _costura(as_c, faixa, min(d.b_viga, d.h), S_LACO_MAX, d.abaixo_do_topo(tirante.y[-1]), S_LACO)
    costura = Laco(n, phi_c, _cima(PONTA_ADOTADA + 1.5 * _lb(d.fck, phi_c, False)), tirante.largura_cm,
                   tuple(tirante.y[-1] + s * (k + 1) for k in range(n)))
    # as armaduras verticais não dispensam os estribos do cortante
    as_e = max(FRACAO_DO_TIRANTE * preciso, vd / 8.0 * para_cm2, d.asw * PONTA_ADOTADA)
    estribos = _verticais(as_e, 0.0, PONTA_ADOTADA, d.s_dente, MINIMO_VERTICAIS)
    as_s = max(vd * para_cm2 + d.da_aba * zona, d.asw * zona)
    try:
        suspensao = _suspensao(as_s, PONTA_ADOTADA, PONTA_ADOTADA + zona, S_SUSPENSAO)
    except PontaNaoAtende:              # sem recorte a norma não pede a suspensão (D-2823)
        return _reta(d)
    return PontaArmada(d, vd, hd, tirante, costura, suspensao, estribos, None,
                       {"tirante": preciso, "tirante_norma": (vd / 1.2 + hd) * para_cm2, "costura": as_c, "suspensao": as_s,
                        "estribos": as_e}, 0.0, d.d_viga)
