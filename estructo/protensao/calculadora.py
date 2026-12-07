"""W.10 (D-289): calculadora de viga e de laje protendidas isoladas (menu Calculadora, botões
`calculadora.viga_protendida` e `calculadora.laje_protendida`). Sem Qt.

Verificação de UMA seção com monocordoalhas engraxadas (pós-tração sem aderência, D-284), a partir da seção
transversal, do cabo na seção e dos esforços característicos na seção, sem apoios, vãos, traçado, modelo nem solver:
é a calculadora do menu «Calculadora», separada da aplicação «Viga protendida» (W.7). A laje é uma faixa de 1 m
(seção retangular de 100 cm) com as cordoalhas por metro.

Reaproveita o motor do VigaCalc (`protensao.vigacalc.protensao_calculo`, D-285) sem mudança: tensões no estádio I
(`_tensoes`), limites do nível de protensão (`_limites`: 17.2.4.3.2 no ato, Tabela 13.4 e 17.3.4 em serviço), ELU com a
ativa não aderente a σpd = σp∞ + Δσp (`_elu`, 17.2.2) e a armadura do ato (`armadura_ato`, 17.2.4.3.2).
Sem traçado, as perdas entram como frações informadas (como no TQS Lajes; hipótese da D-895): P0 = n·Pi·(1 − perda
imediata) e P∞ = P0·(1 − perda diferida).

NBR 6118:2023 com a Emenda 1 de 2026. Unidades da entrada (ADR-0001): m, kN, kN·m, MPa; o núcleo do VigaCalc trabalha
em cm, kN e MPa (compressão negativa). Momentos positivos tracionam embaixo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm

from .vigacalc import protensao_calculo as pc

CM = 100.0
VIGA, LAJE = "viga", "laje"
FAIXA_LAJE = 1.0                       # m, largura da faixa da laje
COMBOS = ("ato", "qp", "freq", "rara")
# cordoalhas usuais (NBR 7483, CP 190 RB, áreas mínimas): Ø (mm) → área (cm²)
CORDOALHAS = {"12,7": 0.987, "15,2": 1.400}


class ErroCalculadora(ValueError):
    """Dado impossível; a mensagem vai para a tela."""


@dataclass(frozen=True)
class DadosProtendida:
    """Entrada: seção, materiais, cabo na seção e esforços característicos na seção.

    Na laje, ``bw`` é ignorado (faixa de 1 m) e ``n`` é o número de cordoalhas por metro (feixe/espaçamento)."""
    elemento: str = VIGA
    bw: float = 0.30                   # m
    h: float = 0.70                    # m
    bf: float | None = None            # m, mesa da seção T (em cima)
    hf: float | None = None            # m
    fck: float = 35.0                  # MPa
    fckj: float = 25.0                 # MPa, no ato da protensão
    n: float = 8.0                     # cordoalhas (viga) ou cordoalhas por metro (laje)
    cordoalha: str = "12,7"
    y_cabo: float = 0.08               # m, ordenada do cabo médio a partir do fundo
    perda_imediata: float = 0.06       # fração de Pi (atrito, encunhamento e encurtamento elástico)
    perda_diferida: float = 0.12       # fração de P0 (retração, fluência e relaxação)
    mg1: float = 0.0                   # kN·m, cargas presentes no ato (peso próprio)
    mg2: float = 0.0                   # kN·m, demais permanentes
    mq: float = 0.0                    # kN·m, variável (com sinal)
    m_hip: float = 0.0                 # kN·m, hiperestático de protensão com P∞ (0 na isostática)
    vg: float = 0.0                    # kN, cortante permanente (g1 + g2)
    vq: float = 0.0                    # kN, cortante variável
    alfa_cabo: float = 0.0             # graus, inclinação do cabo na seção (+ alivia a cortante)
    esbelta: bool = False              # ℓ/dp > 35 (17.2.2); padrão: viga não, laje sim
    nivel: int = 1                     # Tabela 13.4
    psi1: float = 0.4
    psi2: float = 0.3
    dl: float = 0.04                   # m, d′ da armadura passiva
    fyk: float = 500.0                 # MPa
    fywk: float = 500.0                # MPa


@dataclass(frozen=True)
class Tensao:
    """Tensão numa fibra numa combinação, com os limites (MPa, compressão negativa)."""
    combo: str
    fibra: str                         # "inf" ou "sup"
    sigma_t: float                     # maior tensão da envoltória (tração > 0)
    sigma_c: float                     # menor tensão da envoltória (compressão < 0)
    limite_t: float | None             # tração máxima (None = sem limite)
    limite_c: float                    # compressão máxima (negativo)
    criterio: str

    @property
    def ok(self) -> bool:
        if self.sigma_c < self.limite_c - 1e-6:
            return False
        return self.limite_t is None or self.sigma_t <= self.limite_t + 1e-6


@dataclass
class Cortante:
    vsd: float                         # kN
    vp: float                          # kN, componente vertical da protensão (γp aplicado, alivia +)
    # viga (17.4, modelo I)
    vc: float = 0.0
    vrd2: float = 0.0
    asw: float = 0.0                   # cm²/m, com a mínima
    asw_min: float = 0.0
    m0: float = 0.0                    # kN·m
    # laje (19.4.1)
    vrd1: float = 0.0
    sigma_cp: float = 0.0              # MPa
    rho1: float = 0.0
    d: float = 0.0                     # cm

    def ok(self, elemento: str) -> bool:
        return self.vsd <= (self.vrd2 if elemento == VIGA else self.vrd1) + 1e-6


def secao(d: DadosProtendida) -> pc.SecaoProt:
    """A seção bruta dos dados (a mesma do cálculo), para o croqui redesenhar a geometria antes do Calcular (07/12)."""
    return _secao(d)


@dataclass
class ResultadoProtendida:
    dados: DadosProtendida
    sp: pc.SecaoProt
    ap: float                          # cm², por cordoalha
    p_i: float                         # kN, por cordoalha, na saída do macaco
    p0: float                          # kN, total (ou por metro na laje)
    pinf: float                        # kN
    e: float                           # cm, excentricidade (abaixo do centroide +)
    tensoes: list[Tensao]
    md_max: float                      # kN·m
    md_min: float
    delta_sigma_p: tuple[float, float]  # MPa, Δσp no positivo e no negativo (17.2.2)
    as_elu_inf: float                  # cm²
    as_elu_sup: float
    as_min: float
    as_ato_inf: float
    as_ato_sup: float
    dutil: bool
    cortante: Cortante
    nucleo: tuple[float, float]        # kN·m, momentos externos que zeram a tração embaixo / em cima (P∞)
    n_min: float | None                # menor n que atende às tensões em serviço (None: nenhum até o máximo)
    avisos: list[str] = field(default_factory=list)

    @property
    def as_inf(self) -> float:
        """Passiva embaixo (cm²): ELU, mínima onde há tração no ELU e armadura do ato."""
        return max(self.as_elu_inf, self.as_min if self.md_max > 0 else 0.0, self.as_ato_inf)

    @property
    def as_sup(self) -> float:
        return max(self.as_elu_sup, self.as_min if self.md_min < 0 else 0.0, self.as_ato_sup)

    @property
    def ok_servico(self) -> bool:
        return all(t.ok for t in self.tensoes if t.combo != "ato")

    @property
    def ok_ato(self) -> bool:
        return all(t.ok for t in self.tensoes if t.combo == "ato")

    @property
    def ok_elu(self) -> bool:
        return self.dutil and self.as_inf + self.as_sup <= pm.PADRAO.rho_max * self.sp.area + 1e-9

    @property
    def ok(self) -> bool:
        return self.ok_servico and self.ok_ato and self.ok_elu and self.cortante.ok(self.dados.elemento)


def _secao(d: DadosProtendida) -> pc.SecaoProt:
    if d.elemento not in (VIGA, LAJE):
        raise ErroCalculadora("Elemento deve ser viga ou laje.")
    if d.elemento == LAJE:
        return pc.SecaoProt(fx.secao(FAIXA_LAJE * CM, d.h * CM))
    t = d.bf is not None or d.hf is not None
    return pc.SecaoProt(fx.secao(d.bw * CM, d.h * CM, d.bf * CM if t and d.bf else None,
                                 d.hf * CM if t and d.hf else None))


def _parametros(d: DadosProtendida) -> pc.Parametros:
    if d.cordoalha not in CORDOALHAS:
        raise ErroCalculadora(f"Cordoalha desconhecida: {d.cordoalha}.")
    return pc.Parametros(ap=CORDOALHAS[d.cordoalha], nivel=d.nivel, psi1=d.psi1, psi2=d.psi2, fckj=d.fckj,
                         dl=d.dl * CM, fyk=d.fyk, fywk=d.fywk)


def _validar(d: DadosProtendida, sp: pc.SecaoProt) -> None:
    fx.concreto(d.fck)
    if not 0 < d.fckj <= d.fck:
        raise ErroCalculadora("O fckj do ato deve ser positivo e não passar do fck.")
    if d.n <= 0:
        raise ErroCalculadora("Informe ao menos uma cordoalha.")
    if not 0 < d.y_cabo * CM < sp.h:
        raise ErroCalculadora("O cabo deve ficar dentro da altura da seção.")
    for nome, v in (("imediata", d.perda_imediata), ("diferida", d.perda_diferida)):
        if not 0 <= v < 0.5:
            raise ErroCalculadora(f"A perda {nome} deve ficar entre 0 e 50 %.")
    if d.nivel not in (1, 2, 3):
        raise ErroCalculadora("Nível de protensão 1, 2 ou 3 (Tabela 13.4).")
    if not 0 < d.dl * CM < sp.h / 2:
        raise ErroCalculadora("O d′ da passiva deve ficar entre 0 e h/2.")


def _forcas(d: DadosProtendida, par: pc.Parametros) -> tuple[float, float]:
    """(P0, P∞) em kN: Pi = σpi·Ap (9.6.1.2.1), menos as perdas informadas (hipótese D-895)."""
    p0 = d.n * par.pi * (1.0 - d.perda_imediata)
    return p0, p0 * (1.0 - d.perda_diferida)


def _tensoes(d: DadosProtendida, sp: pc.SecaoProt, par: pc.Parametros, p0: float, pinf: float) -> list[Tensao]:
    """Tensões nas fibras extremas (estádio I, seção bruta) no ato (γp = 1,1, 17.2.4.3.2) e nas combinações quase
    permanente, frequente e rara (11.8.3, Tabela 11.2), com a variável presente e ausente (envoltória)."""
    e = (sp.yb - d.y_cabo * CM) / CM                                        # m
    razao_ato = p0 / pinf if pinf > 0 else 1.0
    out = []
    for combo in COMBOS:
        li, ls, lc, crit = pc._limites(par, sp, d.fck, combo)
        if combo == "ato":
            g = par.gama_p_ato
            P = g * p0
            externos = (d.mg1,)
            mp = g * (-p0 * e + d.m_hip * razao_ato)
        else:
            psi = {"qp": par.psi2, "freq": par.psi1, "rara": 1.0}[combo]
            P = pinf
            externos = (d.mg1 + d.mg2 + psi * d.mq, d.mg1 + d.mg2)
            mp = -pinf * e + d.m_hip
        sis, sss = [], []
        for mext in externos:
            si, ss = pc._tensoes(sp, np.array([P]), np.array([mext + mp]))
            sis.append(float(si[0])), sss.append(float(ss[0]))
        for fibra, valores, lt in (("inf", sis, li), ("sup", sss, ls)):
            out.append(Tensao(combo, fibra, max(valores), min(valores), lt, lc, crit))
    return out


def _delta_sigma_p(d: DadosProtendida, sp: pc.SecaoProt, ap_total: float, dp: float) -> float:
    """Δσp das armaduras não aderentes (17.2.2), MPa: ρp = Ap/(bc·dp), com bc = bw (a favor da segurança na T)."""
    rho_p = ap_total / (sp.sec.bw * dp)
    if d.esbelta:
        return min(70.0 + d.fck / (300.0 * rho_p), 210.0)
    return min(70.0 + d.fck / (100.0 * rho_p), 420.0)


def _cortante(d: DadosProtendida, sp: pc.SecaoProt, par: pc.Parametros, pinf: float, md_max: float,
              md_min: float, as_tracionada: float) -> Cortante:
    gf = pm.PADRAO.gama_f
    conc = fx.concreto(d.fck)
    candidatos = [abs(g * d.vg + q * d.vq) for g in (gf, 1.0) for q in (gf, 0.0)]
    v_ext = max(candidatos)
    # componente vertical da protensão (17.4.1.2.1 e 11.7.1): γp = 0,9 se alivia, 1,2 se agrava
    vp_k = pinf * math.sin(math.radians(abs(d.alfa_cabo)))
    vp = 0.9 * vp_k if d.alfa_cabo >= 0 else -par.gama_p_hip_desf * vp_k
    vsd = max(v_ext - vp, 0.0) if v_ext > 0 else 0.0
    dd = sp.h - par.dl                                                        # cm
    bw = sp.sec.bw
    fctd = 0.7 * conc.fctm / pm.PADRAO.gama_c / 10.0                          # kN/cm² (8.2.5, 12.3.3)
    if d.elemento == LAJE:
        # 19.4.1: VRd1 = [τRd·k·(1,2 + 40ρ1) + 0,15σcp]·bw·d, τRd = 0,25·fctd; k = 1 e σcp com 0,9·P∞ (hipóteses
        # conservadoras da D-895: sem contar a passiva que chega ao apoio nem o γp desfavorável)
        sigma_cp = 0.9 * pinf / sp.area * 10.0                                # MPa
        rho1 = min(as_tracionada / (bw * dd), 0.02)
        vrd1 = (0.25 * fctd * 1.0 * (1.2 + 40.0 * rho1) + 0.15 * sigma_cp / 10.0) * bw * dd
        return Cortante(vsd, vp, vrd1=vrd1, sigma_cp=sigma_cp, rho1=rho1, d=dd)
    vc0 = 0.6 * fctd * bw * dd                                                # 17.4.2.2 b
    av2 = 1.0 - d.fck / 250.0
    vrd2 = 0.27 * av2 * conc.fcd * bw * dd                                    # 17.4.2.2 a
    # M0: momento que anula a compressão da protensão na borda tracionada pelo Md máximo (γp = 0,9)
    e = (sp.yb - d.y_cabo * CM) / CM
    positivo = md_max >= -md_min
    if positivo:
        m0 = 0.9 * (pinf * (e + sp.w_inf / sp.area / CM) - d.m_hip)
        msd = max(md_max, 1e-9)
    else:
        m0 = 0.9 * (pinf * (sp.w_sup / sp.area / CM - e) + d.m_hip)
        msd = max(-md_min, 1e-9)
    vc = vc0 * min(1.0 + max(m0, 0.0) / msd, 2.0)
    fywd = par.fywk / 1.15 / 10.0
    asw_min = 0.2 * conc.fctm / par.fywk * bw * 100.0                         # cm²/m (17.4.1.1.1)
    asw = max((vsd - vc) / (0.9 * dd * fywd) * 100.0, asw_min)
    return Cortante(vsd, vp, vc=vc, vrd2=vrd2, asw=asw, asw_min=asw_min, m0=m0, d=dd)


def _calcular(d: DadosProtendida, procurar_n: bool) -> ResultadoProtendida:
    sp = _secao(d)
    par = _parametros(d)
    _validar(d, sp)
    p0, pinf = _forcas(d, par)
    tensoes = _tensoes(d, sp, par, p0, pinf)
    yc = d.y_cabo * CM
    e = sp.yb - yc
    # ELU (11.7.1, Tabela 11.1): γg = 1,4 desfavorável e 1,0 favorável, γq = 1,4 ou ausente, hiperestático com
    # γp = 1,2 desfavorável e 0,9 favorável; o isostático da protensão está na resistência da ativa (17.2.2)
    gf = pm.PADRAO.gama_f
    mg = d.mg1 + d.mg2
    comb = [g * mg + q * d.mq for g in (gf, 1.0) for q in (gf, 0.0)]
    md_max = max(comb) + (par.gama_p_hip_desf if d.m_hip > 0 else par.gama_p_hip_fav) * d.m_hip
    md_min = min(comb) + (par.gama_p_hip_desf if d.m_hip < 0 else par.gama_p_hip_fav) * d.m_hip
    ap_total = d.n * par.ap
    sigma_pinf = pinf / ap_total * 10.0                                       # MPa
    dsp_pos = _delta_sigma_p(d, sp, ap_total, sp.h - yc)
    dsp_neg = _delta_sigma_p(d, sp, ap_total, yc)
    as_i, du_i = pc._elu(sp, d.fck, par, md_max, yc, ap_total, sigma_pinf, dsp_pos) if md_max > 0 else (0.0, True)
    as_s, du_s = pc._elu(sp, d.fck, par, md_min, yc, ap_total, sigma_pinf, dsp_neg) if md_min < 0 else (0.0, True)
    # passiva mínima com ativa não aderente: ρs ≥ ρmin − 0,5·ρp ≥ 0,5·ρmin (Tabela 19.1; nas vigas, a mesma hipótese
    # do motor da viga protendida)
    rho_min = pm.rho_min_tabela(d.fck)
    rho_p = ap_total / sp.area
    as_min = max(rho_min - 0.5 * rho_p, 0.5 * rho_min) * sp.area
    ato = {t.fibra: t.sigma_t for t in tensoes if t.combo == "ato"}
    a_ato_i, a_ato_s = pc.armadura_ato(sp, np.array([ato["inf"]]), np.array([ato["sup"]]), par.sigma_s_ato)
    as_tr = max(as_i, as_min if md_max > 0 else 0.0) if md_max >= -md_min else max(as_s, as_min)
    cort = _cortante(d, sp, par, pinf, md_max, md_min, as_tr)
    wa_i, wa_s = sp.w_inf / sp.area / CM, sp.w_sup / sp.area / CM
    nucleo = (pinf * (e / CM + wa_i) - d.m_hip, -pinf * (wa_s - e / CM) - d.m_hip)
    n_min = _n_minimo(d) if procurar_n else None
    r = ResultadoProtendida(d, sp, par.ap, par.pi, p0, pinf, e, tensoes, md_max, md_min, (dsp_pos, dsp_neg),
                            as_i, as_s, as_min, float(a_ato_i[0]), float(a_ato_s[0]), du_i and du_s, cort, nucleo,
                            n_min)
    if not r.dutil:
        r.avisos.append("ELU: a linha neutra passa do limite de ductilidade (x/d); aumente as cordoalhas, a seção ou "
                        "use armadura de compressão.")
    if not r.ok_ato:
        r.avisos.append("Ato da protensão: tensões fora dos limites de 17.2.4.3.2; protender em etapas, aumentar o fckj "
                        "ou colocar armadura passiva na face tracionada.")
    if not cort.ok(d.elemento):
        if d.elemento == VIGA:
            r.avisos.append("Cortante: VSd passa de VRd2 (bielas, 17.4.2.2); aumente bw ou o fck.")
        else:
            r.avisos.append("Cortante: VSd passa de VRd1 (19.4.1); a laje precisa de armadura transversal ou de mais "
                            "altura.")
    if procurar_n and n_min is None:
        r.avisos.append("Nenhum número de cordoalhas até o máximo atende às tensões em serviço; aumente a seção ou "
                        "a excentricidade.")
    return r


def _n_minimo(d: DadosProtendida) -> float | None:
    """Menor número de cordoalhas que atende às tensões em serviço (como o motor da viga protendida: o ato não melhora
    com mais cordoalhas e pede passiva ou protensão em etapas). Viga: inteiros até 60; laje: passos de 0,05/m até 20/m."""
    passos = range(1, 61) if d.elemento == VIGA else (k * 0.05 for k in range(1, 401))
    for n in passos:
        try:
            if _calcular(replace(d, n=float(n)), procurar_n=False).ok_servico:
                return float(n)
        except (ErroCalculadora, fx.ErroEntrada):
            return None
    return None


def calcular(d: DadosProtendida) -> ResultadoProtendida:
    """Verifica a seção com os dados e procura o menor número de cordoalhas que atende às tensões em serviço."""
    return _calcular(d, procurar_n=True)
