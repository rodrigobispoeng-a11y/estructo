"""V.3: motor do VigaCalc (`cortante.py` do FNSvigas, `b2f2dfd`, D-281), sem mudar o cálculo.
Força cortante em vigas (NBR 6118:2023 + Emenda 1 de 2026, 17.4 e 18.3.3.2): verificação das bielas, parcela Vc,
armadura transversal pelos modelos de cálculo I e II, armadura mínima e espaçamentos máximos.
Sem Qt.

Unidades: kN, cm e kN/cm²; ângulos em graus; fck e fywk em MPa. Só flexão simples (sem força
normal nem protensão): Vc = Vc0 no modelo I e Vc = Vc1 no modelo II.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.vigas import parametros as pm
from estructo.vigas.flexao import Concreto, ErroEntrada, _n

FYWD_MAX = 43.5             # kN/cm²: fywd ≤ 435 MPa (17.4.2.2)
MODELO_I, MODELO_II = "I", "II"


def fywd(fywk: float, crit: pm.Criterios = pm.PADRAO) -> float:
    """Tensão de cálculo na armadura transversal (kN/cm²): fyd, limitada a 435 MPa."""
    return min(fywk / crit.gama_s / 10.0, FYWD_MAX)


def fctd(conc: Concreto, crit: pm.Criterios = pm.PADRAO) -> float:
    """fctd = fctk,inf/γc, com fctk,inf = 0,7·fctm (8.2.5), em kN/cm²."""
    return 0.7 * conc.fctm / crit.gama_c / 10.0


def alpha_v2(fck: float) -> float:
    return 1.0 - fck / 250.0


def taxa_minima(conc: Concreto, fywk: float) -> float:
    """ρsw,min = 0,2·fctm/fywk (17.4.1.1.1)."""
    return 0.2 * conc.fctm / fywk


@dataclass
class ResultadoCortante:
    modelo: str
    theta: float             # graus (45 no modelo I)
    alpha: float             # graus, inclinação dos estribos
    bw: float
    d: float
    vsd: float               # kN, em módulo
    conc: Concreto
    fywk: float              # MPa
    fywd: float              # kN/cm²
    av2: float
    vrd2: float
    vc0: float
    vc: float                # Vc0 (modelo I) ou Vc1 (modelo II)
    vsw: float               # parcela dos estribos (≥ 0)
    fator: float             # Vsw = (Asw/s)·0,9·d·fywd·fator
    asw_calc: float          # cm²/cm, todos os ramos
    asw_min: float           # cm²/cm
    vsd_min: float           # kN: cortante resistida com a armadura mínima
    s_max: float             # cm (18.3.3.2)
    st_max: float            # cm, entre ramos (18.3.3.2)
    avisos: list[str] = field(default_factory=list)
    vsd_asw: float | None = None   # kN: VSd reduzido junto aos apoios, só para Asw (17.4.1.2.1)
    # D-2454: o cálculo com o d da flexão, quando o d do cortante vem do yg da faixa: dele saem aℓ e os espaçamentos
    da_flexao: "ResultadoCortante | None" = None

    @property
    def d_banzo(self) -> float:
        """d (cm) que acompanha aℓ no banzo tracionado: o da flexão."""
        return self.d if self.da_flexao is None else self.da_flexao.d

    @property
    def vsd_estribos(self) -> float:
        """VSd com que os estribos são calculados: o reduzido, quando há (17.4.1.2.1)."""
        return self.vsd if self.vsd_asw is None else self.vsd_asw

    @property
    def asw(self) -> float:
        """Armadura transversal a dispor (cm²/cm), respeitada a mínima."""
        return max(self.asw_calc, self.asw_min)

    @property
    def usa_minima(self) -> bool:
        return self.asw_calc <= self.asw_min

    @property
    def bielas_ok(self) -> bool:
        return self.vsd <= self.vrd2 * (1 + 1e-9)

    @property
    def ok(self) -> bool:
        return self.bielas_ok

    @property
    def a_l(self) -> float:
        """Decalagem do diagrama de força no banzo tracionado (cm): 17.4.2.2 c no modelo I,
        17.4.2.3 c no modelo II, com VSd,máx = VSd. aℓ = d com VSd ≤ Vc (D18); no mínimo 0,5d,
        ou 0,2d com estribos a 45°; no máximo d."""
        if self.da_flexao is not None:
            return self.da_flexao.a_l
        if self.vsd <= self.vc + 1e-9:
            return self.d
        cot_a = 1.0 / math.tan(math.radians(self.alpha))
        if self.modelo == MODELO_I:
            a = self.d * (self.vsd / (2.0 * (self.vsd - self.vc)) * (1.0 + cot_a) - cot_a)
        else:
            cot_t = 1.0 / math.tan(math.radians(self.theta))
            a = 0.5 * self.d * (self.vsd / (self.vsd - self.vc) * (cot_t + cot_a) - cot_a)
        minimo = 0.2 if abs(self.alpha - 45.0) < 1e-9 else 0.5
        return min(max(a, minimo * self.d), self.d)


def _angulos(modelo: str, theta: float, alpha: float) -> tuple[float, float]:
    if modelo not in (MODELO_I, MODELO_II):
        raise ErroEntrada("Modelo de cálculo deve ser I ou II.")
    if not 45.0 <= alpha <= 90.0:
        raise ErroEntrada("A inclinação dos estribos deve ficar entre 45° e 90° (17.4.1.1.5).")
    if modelo == MODELO_I:
        return 45.0, alpha
    if not 30.0 <= theta <= 45.0:
        raise ErroEntrada("No modelo II o ângulo θ das bielas fica entre 30° e 45° (17.4.2.3).")
    return theta, alpha


def dimensionar(bw: float, d: float, conc: Concreto, vsd: float, modelo: str = MODELO_I,
                theta: float = 45.0, alpha: float = 90.0, fywk: float = 500.0,
                crit: pm.Criterios = pm.PADRAO, vsd_asw: float | None = None
                ) -> ResultadoCortante:
    """Armadura transversal (17.4.2.2 e 17.4.2.3) para a cortante de cálculo vsd (kN).
    vsd_asw é o VSd reduzido junto aos apoios (17.4.1.2.1): entra só em Vc e Vsw; as bielas,
    os espaçamentos máximos e aℓ ficam com o vsd inteiro."""
    if bw <= 0 or d <= 0:
        raise ErroEntrada("bw e d devem ser positivos.")
    theta, alpha = _angulos(modelo, theta, alpha)
    vsd = abs(vsd)
    if vsd_asw is not None:
        vsd_asw = min(abs(vsd_asw), vsd)
    ve = vsd if vsd_asw is None else vsd_asw
    ta, sa, ca = math.tan(math.radians(theta)), math.sin(math.radians(alpha)), \
        math.cos(math.radians(alpha))
    cot_a = ca / sa
    fyw = fywd(fywk, crit)
    av2 = alpha_v2(conc.fck_do_alpha_v2)
    vc0 = 0.6 * fctd(conc, crit) * bw * d

    if modelo == MODELO_I:
        vrd2 = 0.27 * av2 * conc.fcd * bw * d
        vc = vc0
        fator = sa + ca
    else:
        s_t = math.sin(math.radians(theta))
        vrd2 = 0.54 * av2 * conc.fcd * bw * d * s_t ** 2 * (cot_a + 1.0 / ta)
        if ve <= vc0:
            vc = vc0
        elif ve >= vrd2:
            vc = 0.0
        else:
            vc = vc0 * (vrd2 - ve) / (vrd2 - vc0)
        fator = (cot_a + 1.0 / ta) * sa

    braco = 0.9 * d * fyw * fator
    vsw = max(ve - vc, 0.0)
    asw_calc = vsw / braco
    asw_min = taxa_minima(conc, fywk) * bw * sa
    vsw_min = asw_min * braco
    if modelo == MODELO_I:
        vsd_min = vc0 + vsw_min
    else:
        # VSd,mín = Vsw,mín + Vc1(VSd,mín), com Vc1 linear entre Vc0 e VRd2 (resolvido exato)
        vsd_min = min(vc0 + vsw_min * (1.0 - vc0 / vrd2), vrd2)

    s_max = min(0.6 * d, 30.0) if vsd <= 0.67 * vrd2 else min(0.3 * d, 20.0)
    st_max = min(d, 80.0) if vsd <= 0.20 * vrd2 else min(0.6 * d, 35.0)

    r = ResultadoCortante(
        modelo=modelo, theta=theta, alpha=alpha, bw=bw, d=d, vsd=vsd, conc=conc, fywk=fywk,
        fywd=fyw, av2=av2, vrd2=vrd2, vc0=vc0, vc=vc, vsw=vsw, fator=fator, asw_calc=asw_calc,
        asw_min=asw_min, vsd_min=vsd_min, s_max=s_max, st_max=st_max,
        vsd_asw=vsd_asw)
    if not r.bielas_ok:
        r.avisos.append(f"VSd = {_n(vsd, 1)} kN maior que VRd2 = {_n(vrd2, 1)} kN: as bielas "
                        "comprimidas esmagam. Aumente a seção (bw ou h) ou o fck.")
    return r


# ---------------------------------------------------------------- ligação mesa-alma (18.3.7)

ASF_MIN = 0.015          # cm²/cm: 1,5 cm²/m em toda a largura útil da mesa (18.3.7)


@dataclass
class LigacaoMesaAlma:
    """Plano de ligação entre a aba da mesa comprimida e a alma da seção T (18.3.7, D41).

    A força de compressão da aba, Fc,aba, varia ao longo da viga como o momento; a sua taxa de
    variação por unidade de comprimento é o fluxo de cisalhamento no plano vertical aba-alma:
    q = dFc,aba/dx = (Fc,aba/Fc)·VSd/z. O plano tem espessura hf; as bielas da mesa trabalham a
    45° (como no modelo I) e a armadura transversal à alma costura o plano."""

    vsd: float               # kN, em módulo (o mesmo VSd das bielas da alma)
    hf: float                # cm
    bf: float                # cm
    b_aba: float             # cm, a aba mais larga (governa)
    fc: float                # kN, resultante de compressão total no ELU (= força nas barras tracionadas)
    fc_aba: float            # kN, parcela da aba mais larga
    z: float                 # cm, braço de alavanca MRd/Fc
    na_mesa: bool            # bloco comprimido dentro da mesa (fc_aba/fc = b_aba/bf)
    conc: Concreto
    fywk: float              # MPa
    fywd: float              # kN/cm²
    av2: float
    q: float                 # kN/cm, fluxo de cisalhamento no plano
    tau_sd: float            # kN/cm², q/hf
    tau_rd2: float           # kN/cm², 0,27·αv2·fcd
    asf_calc: float          # cm²/cm, q/fywd (θ = 45°)
    asf_min: float = ASF_MIN

    @property
    def fracao(self) -> float:
        return self.fc_aba / self.fc

    @property
    def asf(self) -> float:
        """Armadura a dispor no plano de ligação (cm²/cm), respeitada a mínima de 1,5 cm²/m."""
        return max(self.asf_calc, self.asf_min)

    @property
    def usa_minima(self) -> bool:
        return self.asf_calc <= self.asf_min

    @property
    def ok(self) -> bool:
        return self.tau_sd <= self.tau_rd2 * (1 + 1e-9)


def ligacao_mesa_alma(vsd: float, mrd: float, fc: float, fc_aba: float, b_aba: float,
                      bf: float, hf: float, na_mesa: bool, conc: Concreto,
                      fywk: float = 500.0, crit: pm.Criterios = pm.PADRAO) -> LigacaoMesaAlma:
    """Verificação do plano de ligação aba-alma (18.3.7, D41). vsd em kN; mrd em kN·cm; fc e
    fc_aba em kN, do estado-limite último da seção (verificação da flexão)."""
    if hf <= 0 or b_aba <= 0 or fc <= 0 or mrd <= 0:
        raise ErroEntrada("A ligação mesa-alma pede seção T com aba e momento resistente.")
    z = mrd / fc
    q = abs(vsd) * (fc_aba / fc) / z
    fyw = fywd(fywk, crit)
    av2 = alpha_v2(conc.fck_do_alpha_v2)
    return LigacaoMesaAlma(
        vsd=abs(vsd), hf=hf, bf=bf, b_aba=b_aba, fc=fc, fc_aba=fc_aba, z=z, na_mesa=na_mesa,
        conc=conc, fywk=fywk, fywd=fyw, av2=av2, q=q, tau_sd=q / hf,
        tau_rd2=0.27 * av2 * conc.fcd, asf_calc=q / fyw)


# ---------------------------------------------------------------- armadura de suspensão (18.3.6)

APOIO, APOIADA = "apoio", "apoiada"
PAPEIS = {APOIO: "Outra viga apoia-se nesta", APOIADA: "Esta viga apoia-se na outra"}
INFERIORES, SUPERIORES, PENDURADA = "inferiores", "superiores", "pendurada"
NIVEIS = {INFERIORES: "Faces inferiores no mesmo nível",
          SUPERIORES: "Faces superiores no mesmo nível",
          PENDURADA: "Viga apoiada pendurada"}
FRACAO_APOIO = 0.75          # mínimo do tirante na viga de apoio (18.3.6)
FRACAO_APOIADA = 0.25        # máximo do tirante na viga apoiada (18.3.6)
S_PRATICO = 5.0              # cm: abaixo disso os estribos atrapalham a concretagem


@dataclass
class Suspensao:
    """Armadura de suspensão num cruzamento de vigas (18.3.6, D42).

    A viga apoiada entrega a reação na parte de baixo da viga de apoio, pelas bielas que descem
    até o seu banzo inferior; a treliça da viga de apoio só recebe carga no banzo comprimido, de
    cima. Os estribos de suspensão são o tirante que leva a força Fd de baixo para cima, e
    somam-se aos da cortante e da torção. "Esta viga" é a viga calculada no aplicativo."""

    nome: str                # a outra viga do cruzamento
    papel: str               # APOIO (esta recebe a outra) ou APOIADA (esta se apoia na outra)
    nivel: str               # INFERIORES, SUPERIORES ou PENDURADA (já corrigido)
    fk: float                # kN, força característica transmitida
    fd: float                # kN
    h_apoio: float           # cm
    h_apoiada: float         # cm
    b_apoio: float           # cm, largura da viga de apoio (faixa do tirante na pendurada)
    continua: bool           # esta viga continua além do cruzamento
    fywk: float              # MPa
    fywd: float              # kN/cm²
    fator: float             # redução 1 − hd/h_apoio (faces superiores no mesmo nível)
    as_total: float          # cm², tirante Fd·fator/fywd
    fracao: float            # parcela do tirante que fica nesta viga
    as_viga: float           # cm², nesta viga
    extensao: float          # cm, faixa máxima onde a parcela é distribuída nesta viga
    avisos: list[str] = field(default_factory=list)

    @property
    def hd(self) -> float:
        """Diferença de nível entre as faces inferiores (cm), com as superiores no mesmo nível."""
        return self.h_apoio - self.h_apoiada if self.nivel == SUPERIORES else 0.0

    @property
    def asw(self) -> float:
        """Parcela desta viga por unidade de comprimento na faixa máxima (cm²/cm)."""
        return self.as_viga / self.extensao if self.extensao > 0 else 0.0

    @property
    def esta_e_apoio(self) -> bool:
        return self.papel == APOIO

    def regiao(self, est) -> tuple[float, float, int]:
        """Estribos na faixa do cruzamento com os da cortante e da torção (17.7.2.3): exigido
        por ramo (cm²/cm), espaçamento s (cm, para baixo a 0,5 cm) e o número de estribos na
        faixa. est é o torcao.Estribos da viga."""
        por_ramo = est.por_ramo + self.asw / est.ramos
        s = min(est.area_ramo / por_ramo, est.s_max) if por_ramo > 0 else est.s_max
        s = math.floor(min(s, est.s) * 2.0 + 1e-9) / 2.0
        n = math.ceil(self.extensao / s - 1e-9) if s > 0 else 0
        return por_ramo, s, n


def suspensao(nome: str, papel: str, nivel: str, fk: float, h_esta: float, h_outra: float,
              b_apoio: float, continua: bool, fywk: float = 500.0,
              crit: pm.Criterios = pm.PADRAO) -> Suspensao:
    """Armadura de suspensão de um cruzamento (18.3.6, D42). fk em kN (reação característica
    transmitida pela viga apoiada); alturas e largura em cm.

    Não pendurada: tirante As = Fd·fator/fywd, com fator = 1 − hd/h_apoio quando as faces
    superiores estão no mesmo nível (1 com as inferiores no mesmo nível); no mínimo 75 % na viga
    de apoio, em até h_apoio (h/2 de cada lado do cruzamento), e no máximo 25 % na apoiada, em
    até h_apoiada; a viga que não continua além do cruzamento recebe a sua parcela em h/2.
    Pendurada (a face inferior da apoiada abaixo da da viga de apoio): As1 = Fd/fywd inteira na
    apoiada, na largura da viga de apoio, com os ramos até o topo da viga de apoio, e
    As2 = Fd/(2·fywd) na viga de apoio, em h_apoio (Bastos, Fusco)."""
    if papel not in PAPEIS or nivel not in NIVEIS:
        raise ErroEntrada("Suspensão: papel ou nível das vigas desconhecido.")
    if fk <= 0 or h_esta <= 0 or h_outra <= 0:
        raise ErroEntrada("Suspensão: informe a força transmitida e as alturas das vigas.")
    h_apoio, h_apoiada = (h_esta, h_outra) if papel == APOIO else (h_outra, h_esta)
    avisos = []
    if nivel == SUPERIORES and h_apoiada > h_apoio + 1e-9:
        nivel = PENDURADA
        avisos.append(f"Suspensão ({nome}): com as faces superiores no mesmo nível, a viga "
                      f"apoiada (h = {_n(h_apoiada, 0)} cm) é mais alta que a de apoio "
                      f"(h = {_n(h_apoio, 0)} cm) e fica pendurada; calculada como pendurada.")
    fd = crit.gama_f * fk
    fyw = fywd(fywk, crit)
    fator = h_apoiada / h_apoio if nivel == SUPERIORES else 1.0
    as_total = fd * fator / fyw
    h_esta_ = h_apoio if papel == APOIO else h_apoiada
    faixa = h_esta_ if continua else h_esta_ / 2.0
    if nivel == PENDURADA:
        if papel == APOIO:
            fracao, as_viga = 0.5, fd / (2.0 * fyw)
        else:
            if b_apoio <= 0:
                raise ErroEntrada(f"Suspensão ({nome}): na viga pendurada informe a largura b "
                                  "da viga de apoio, onde ficam os estribos de suspensão.")
            fracao, as_viga, faixa = 1.0, as_total, b_apoio
    else:
        fracao = FRACAO_APOIO if papel == APOIO else FRACAO_APOIADA
        as_viga = fracao * as_total
    return Suspensao(nome=nome, papel=papel, nivel=nivel, fk=fk, fd=fd, h_apoio=h_apoio,
                     h_apoiada=h_apoiada, b_apoio=b_apoio, continua=continua, fywk=fywk,
                     fywd=fyw, fator=fator, as_total=as_total, fracao=fracao, as_viga=as_viga,
                     extensao=faixa, avisos=avisos)


# ---------------------------------------------------------------- barras dobradas (D47)

FRACAO_DOBRADAS = 0.60      # 17.4.1.1.3: no máximo 60 % do esforço resistido pela armadura
TENSAO_DOBRADAS = 0.70      # 17.4.2.2: fywd ≤ 0,7·fyd nas barras dobradas (e ≤ 435 MPa)
PINO_DOBRA = {"CA-25": 10.0, "CA-50": 15.0, "CA-60": 18.0}     # 18.2.2, em múltiplos de Ø


def fator_inclinacao(modelo: str, theta: float, alpha: float) -> float:
    """Fator da armadura de inclinação α em Vsw = (A/s)·0,9·d·fywd·fator: sen α + cos α no
    modelo I (17.4.2.2) e (cotg α + cotg θ)·sen α no modelo II (17.4.2.3)."""
    sa, ca = math.sin(math.radians(alpha)), math.cos(math.radians(alpha))
    if modelo == MODELO_I:
        return sa + ca
    return (ca / sa + 1.0 / math.tan(math.radians(theta))) * sa


def capacidade(cort: ResultadoCortante, asw: float) -> float:
    """Maior VSd (kN) que a seção resiste com os estribos asw (cm²/cm, todos os ramos) e o
    concreto: Vc0 + Vsw no modelo I; no modelo II, com Vc1 linear entre Vc0 e VRd2, resolvido
    exato (VSd = Vc0 + Vsw·(1 − Vc0/VRd2)). Limitada a VRd2."""
    vsw = asw * 0.9 * cort.d * cort.fywd * cort.fator
    if cort.modelo == MODELO_I:
        return min(cort.vc0 + vsw, cort.vrd2)
    return min(cort.vc0 + vsw * (1.0 - cort.vc0 / cort.vrd2), cort.vrd2)


@dataclass
class BarrasDobradas:
    """Barras dobradas (cavaletes) que somam com os estribos na armadura transversal da
    cortante (17.4.1.1.3, 17.4.2.2, 18.2.2 e 18.3.3.3; decisão D47).

    Cada plano tem n barras de Ø com inclinação α, a s uma do outro ao longo da viga. Pela
    treliça de Mörsch, um conjunto de planos espaçados de s resiste a Vsb = (Asb/s)·0,9·d·fywd·
    fator, como os estribos, com fywd ≤ 0,7·fyd. As barras dobradas resistem no máximo a 60 %
    de Vsw; os estribos ficam com o resto, e nunca abaixo da armadura mínima. São cavaletes
    independentes, não descontados da armadura longitudinal de flexão (D47)."""

    phi: float               # mm
    n: int                   # barras por plano
    alpha: float             # graus
    aco: str
    fyd: float               # kN/cm²
    fywd: float              # kN/cm², mín(0,7·fyd; 43,5)
    d: float                 # cm
    modelo: str
    theta: float
    fator: float             # sen α + cos α (I) ou (cotg α + cotg θ)·sen α (II)
    s: float                 # cm, entre planos (adotado)
    s_max: float             # cm, 0,6·d·(1 + cotg α) (18.3.3.3.2)
    area_plano: float        # cm², n·A1
    vsw: float               # kN, esforço da armadura transversal sem as dobradas
    vsb: float               # kN, o que os planos resistem

    @property
    def vsb_util(self) -> float:
        """Parcela aproveitada (kN): no máximo 60 % de Vsw (17.4.1.1.3)."""
        return min(self.vsb, FRACAO_DOBRADAS * self.vsw)

    @property
    def limitada(self) -> bool:
        return self.vsb > FRACAO_DOBRADAS * self.vsw + 1e-9

    @property
    def fracao(self) -> float:
        return self.vsb_util / self.vsw if self.vsw > 0 else 0.0

    @property
    def vsw_estribos(self) -> float:
        return max(self.vsw - self.vsb_util, 0.0)

    @property
    def aproveitamento(self) -> float:
        """Tensão nas dobradas sobre fywd: As,calc/As,ef das ancoragens (18.3.3.3.1)."""
        return self.vsb_util / self.vsb if self.vsb > 0 else 0.0

    @property
    def uteis(self) -> bool:
        """Há esforço para as dobradas (sem ele, a mínima de estribos governa)."""
        return self.vsw > 1e-9

    @property
    def s_ok(self) -> bool:
        return self.s <= self.s_max + 1e-9

    @property
    def pino(self) -> float:
        """Diâmetro interno da dobra (cm): 10Ø no CA-25, 15Ø no CA-50 e 18Ø no CA-60 (18.2.2)."""
        return PINO_DOBRA.get(self.aco, 15.0) * self.phi / 10.0

    @property
    def asb(self) -> float:
        """Taxa das dobradas (cm²/cm): área de um plano sobre s."""
        return self.area_plano / self.s


def barras_dobradas(cort: ResultadoCortante, phi: float, n: int, alpha: float = 45.0,
                    aco: str = "CA-50", s: float | None = None,
                    crit: pm.Criterios = pm.PADRAO) -> BarrasDobradas:
    """Contribuição dos planos de barras dobradas (D47). s None ou 0: o máximo de 18.3.3.3.2,
    para baixo a 0,5 cm."""
    if n < 1 or phi <= 0:
        raise ErroEntrada("Barras dobradas: informe a bitola e pelo menos uma barra por plano.")
    if not 45.0 <= alpha <= 90.0 - 1e-9:
        raise ErroEntrada("Barras dobradas: a inclinação fica entre 45° e 90° (17.4.1.1.5).")
    cot_a = 1.0 / math.tan(math.radians(alpha))
    s_max = 0.6 * cort.d * (1.0 + cot_a)
    if not s or s <= 0:
        s = math.floor(s_max * 2.0 + 1e-9) / 2.0
    fyd = pm.ACOS[aco] / crit.gama_s / 10.0
    fyw = min(TENSAO_DOBRADAS * fyd, FYWD_MAX)
    fator = fator_inclinacao(cort.modelo, cort.theta, alpha)
    area = n * pm.area_barra(phi)
    vsb = area / s * 0.9 * cort.d * fyw * fator
    return BarrasDobradas(phi=phi, n=int(n), alpha=alpha, aco=aco, fyd=fyd, fywd=fyw, d=cort.d,
                          modelo=cort.modelo, theta=cort.theta, fator=fator, s=s, s_max=s_max,
                          area_plano=area, vsw=cort.vsw, vsb=vsb)


def com_dobradas(cort: ResultadoCortante, dob: BarrasDobradas) -> ResultadoCortante:
    """A cortante dos estribos quando as dobradas ficam com Vsb,útil: Asw/s calculado para
    Vsw − Vsb,útil, com a mesma mínima (17.4.1.1.1: a mínima é de estribos)."""
    from dataclasses import replace
    braco = 0.9 * cort.d * cort.fywd * cort.fator
    return replace(cort, asw_calc=dob.vsw_estribos / braco, avisos=list(cort.avisos))
