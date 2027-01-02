"""W.10b (05/12/2026): calculadora de viga protendida com o funcionamento do V-PRO do TQS. Sem Qt.

Pedido do Eng. Rodrigo (05/12/2026, thread «Fazer a fatia 5 das calculadoras isoladas»): copiar o funcionamento do
V-PRO (cabos por pontos, etapas, seções, resultados por seção), validar com ele, e:
- a viga vem do MODELADOR: o usuário marca a viga como protendida e a calculadora puxa a geometria (idêntica à do
  modelo), as cargas e os esforços do processamento global (`viga_do_modelo`);
- ou trabalha AVULSA, só biapoiada: vão, largura dos pilares, bw, h e os momentos e cortantes máximos (`viga_avulsa`).

Convenções (as do V-PRO): x em cm a partir da face externa do primeiro apoio; z do cabo em cm a partir do fundo;
θ em graus (positivo subindo para a direita); esforços em kN e kN·m (a tela mostra tf com 1 tf = 10 kN, como o V-PRO
e o VigaCalc); M positivo traciona embaixo; tensão em MPa, compressão negativa.

Motor: o do FNSvigas/VigaCalc (`vigacalc.protensao_calculo`): perdas por cabo (`perdas`: atrito 9.6.3.3.2.2,
encunhamento 9.6.3.3.2.3, encurtamento elástico 9.6.3.3.2.1, progressivas 9.6.3.4.2), hiperestático pelos elementos
de Hermite (`_fe`), limites de tensão (`_limites`, 17.2.4.3.2 e 17.3.4), ELU com a ativa não aderente (`_elu`, 17.2.2),
armadura do ato (`armadura_ato`, 17.2.4.3.2). O cabo entre dois pontos é a cúbica de Hermite pelos z e θ dos pontos
(conferido no V-PRO, V1 do EST-VPRO: com θ = 0, z = z0 + (z1 − z0)·(3t² − 2t³)).

Hipóteses desta fatia (D-896, a confirmar na validação contra o V-PRO):
- o esforço normal da viga no pórtico (Ns do V-PRO) não entra: só a protensão comprime a seção (a favor da tração
  embaixo, contra a compressão em cima);
- a carga variável do processamento global vem somada (natureza Q com fator 1): Mq,máx = parte positiva, Mq,mín =
  parte negativa, sem alternância de vãos além da que o global já fez.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.protensao.vigacalc import esforcos as ef
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm

KN_TF = pc.KN_TF

# cordoalhas do V-PRO: (área cm², fptk MPa). CP190 RB: as áreas do critério do V-PRO (VPROCRT.DAT, 0,99 e 1,40);
# CP210 RB: NBR 7483 (1,01 e 1,43)
CORDOALHAS = {
    "CP190 RB 12,7": (0.99, 1900.0),
    "CP190 RB 15,2": (1.40, 1900.0),
    "CP210 RB 12,7": (1.01, 2100.0),
    "CP210 RB 15,2": (1.43, 2100.0),
}
PROTENSAO = {"Esquerda": "ini", "Direita": "fim", "Bilateral": "ambas"}
PLACAS = ("Vertical", "Horizontal")
# resultados do V-PRO (Res.): combinação de serviço de cada um
RES = ("ELS-D", "ELS-F", "ELS-ATO", "ELU")
COMBO_DO_RES = {"ELS-D": "qp", "ELS-F": "freq", "ELS-ATO": "ato"}

# critérios padrão do V-PRO (VPROCRT.DAT lido em 05/12/2026): cabo a 8 cm da face no ponto baixo e no alto, ponta
# a 5 cm da face externa, trecho reto de 50 cm na ancoragem, fcj = 70 % do fck, φ = 2,0, εcs = 0,00038, μ = 0,05,
# k = 0,0005/m, encunhamento 6 mm, γp = 1,2/0,9 e 1,1 no ato, Ep = 200 GPa
COBRIMENTO_CABO = 8.0
PONTA_CABO = 5.0
RETO_ANCORAGEM = 50.0


class ErroVPro(ValueError):
    pass


def parametros_vpro(**kw) -> pc.Parametros:
    """Parâmetros do VigaCalc com os padrões do V-PRO."""
    base = dict(ap=0.99, fptk=1900.0, fpyk=1710.0, ep=200_000.0, mu=0.05, k=0.0005, encunhamento=6.0,
                gama_p_ato=1.1, gama_p_hip_desf=1.2, gama_p_hip_fav=0.9, phi=2.0, eps_cs=-0.00038, dl=5.0,
                relaxacao="RN")
    base.update(kw)
    return pc.Parametros(**base)


# ---------------------------------------------------------------------------------------------- cabo
@dataclass(frozen=True)
class Ponto:
    x: float          # cm
    z: float          # cm do fundo
    theta: float = 0.0  # graus


@dataclass
class Cabo:
    nome: str
    n: int = 4
    cordoalha: str = "CP190 RB 12,7"
    protensao: str = "Esquerda"
    placas: str = "Vertical"
    elevacao: list[Ponto] = field(default_factory=list)

    @property
    def area(self) -> float:
        return CORDOALHAS[self.cordoalha][0]

    @property
    def fptk(self) -> float:
        return CORDOALHAS[self.cordoalha][1]

    @property
    def x0(self) -> float:
        return self.elevacao[0].x

    @property
    def x1(self) -> float:
        return self.elevacao[-1].x

    def z(self, x: float) -> float:
        """z (cm) pela cúbica de Hermite entre os pontos vizinhos; fora do cabo, o z da ponta."""
        pts = self.elevacao
        if x <= pts[0].x:
            return pts[0].z
        if x >= pts[-1].x:
            return pts[-1].z
        for a, b in zip(pts, pts[1:]):
            if x <= b.x:
                h = b.x - a.x
                t = (x - a.x) / h
                h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
                h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
                ma, mb = math.tan(math.radians(a.theta)), math.tan(math.radians(b.theta))
                return h00 * a.z + h10 * h * ma + h01 * b.z + h11 * h * mb
        return pts[-1].z

    def validar(self, h: float) -> None:
        if self.n < 1:
            raise ErroVPro(f"{self.nome}: o cabo precisa de pelo menos uma cordoalha.")
        if self.cordoalha not in CORDOALHAS:
            raise ErroVPro(f"{self.nome}: cordoalha «{self.cordoalha}» desconhecida.")
        if self.protensao not in PROTENSAO:
            raise ErroVPro(f"{self.nome}: protensão «{self.protensao}» desconhecida.")
        if len(self.elevacao) < 2:
            raise ErroVPro(f"{self.nome}: o traçado precisa de pelo menos dois pontos.")
        xs = [p.x for p in self.elevacao]
        if any(b <= a for a, b in zip(xs, xs[1:])):
            raise ErroVPro(f"{self.nome}: os pontos do traçado devem ter x crescente.")
        for p in self.elevacao:
            if not 0.0 < p.z < h:
                raise ErroVPro(f"{self.nome}: o ponto em x = {p.x:.0f} cm sai da seção (z = {p.z:.1f} cm).")


def copiar_cabo(c: Cabo, nome: str) -> Cabo:
    return Cabo(nome, c.n, c.cordoalha, c.protensao, c.placas, list(c.elevacao))


def rapido_3_pontos(viga: "VigaVPro", nome: str, z_ponta: float, z_baixo: float, n: int = 4) -> Cabo:
    """Edição rápida por 3 pontos do V-PRO (biapoiada): pontas, trecho reto e ponto baixo no meio do vão."""
    a, b = PONTA_CABO, viga.comprimento - PONTA_CABO
    pts = [Ponto(a, z_ponta), Ponto(a + RETO_ANCORAGEM, z_ponta), Ponto(0.5 * (viga.eixos[0] + viga.eixos[-1]), z_baixo),
           Ponto(b - RETO_ANCORAGEM, z_ponta), Ponto(b, z_ponta)]
    return Cabo(nome, n, elevacao=pts)


def cabo_padrao(viga: "VigaVPro", nome: str = "C1", n: int = 4) -> Cabo:
    """Traçado padrão do V-PRO: pontas a 5 cm das faces externas no centroide, 50 cm retos, ponto baixo a 8 cm do
    fundo no meio de cada vão e ponto alto a 8 cm do topo no eixo dos apoios internos, todos com θ = 0 (V1 do
    EST-VPRO: (5;25) (55;25) (515;8) (975;25) (1025;25))."""
    sp = pc.SecaoProt(viga.secao)
    yc = round(sp.yb, 1)
    a, b = PONTA_CABO, viga.comprimento - PONTA_CABO
    pts = [Ponto(a, yc), Ponto(a + RETO_ANCORAGEM, yc)]
    eixos = viga.eixos
    for k, (e0, e1) in enumerate(zip(eixos, eixos[1:])):
        pts.append(Ponto(0.5 * (e0 + e1), COBRIMENTO_CABO))
        if k < len(eixos) - 2:
            pts.append(Ponto(e1, viga.secao.h - COBRIMENTO_CABO))
    pts += [Ponto(b - RETO_ANCORAGEM, yc), Ponto(b, yc)]
    return Cabo(nome, n, elevacao=pts)


# ---------------------------------------------------------------------------------------------- viga
@dataclass(frozen=True)
class Etapa:
    pp: float = 100.0          # % do peso próprio atuante
    fck: float = 70.0          # % do fck na data
    cabos: tuple[str, ...] = ()  # cabos protendidos nesta etapa (vazio na 1ª = todos)


@dataclass
class VigaVPro:
    nome: str
    comprimento: float                       # cm, face externa a face externa
    apoios: list[tuple[float, float]]        # cm, (face esquerda, face direita) de cada apoio
    secao: fx.Secao                          # cm
    fck: float                               # MPa
    modelo: ef.Modelo                        # m e tf (VigaCalc), nós nos eixos dos apoios: o hiperestático
    # esforços característicos por natureza, em x (cm): do processamento global ou da entrada avulsa
    x: np.ndarray
    mg: np.ndarray
    mq: np.ndarray
    vg: np.ndarray
    vq: np.ndarray
    mpp: np.ndarray                          # só o peso próprio (ato da protensão)
    origem: str = "avulsa"                   # "modelo" ou "avulsa"
    s_inicio: float = 0.0                    # m, s do eixo da viga do modelo na face externa do 1º apoio
    cabos: list[Cabo] = field(default_factory=list)
    etapas: list[Etapa] = field(default_factory=lambda: [Etapa()])
    secoes: list[float] = field(default_factory=list)   # cm
    # VP.7 (06/12/2026): o que o V-PRO recebe do pórtico do TQS além de M e V. None = zero ou o mesmo do ELU.
    n: np.ndarray | None = None              # kN, normal característico (compressão +) no ELU, em x
    n_pp: np.ndarray | None = None           # kN, só o do peso próprio (ato da protensão)
    mg_els: np.ndarray | None = None         # kN·m, quando o pórtico do ELS difere do do ELU (o TQS tem os dois)
    mq_els: np.ndarray | None = None
    n_els: np.ndarray | None = None          # kN, compressão +

    @property
    def eixos(self) -> list[float]:
        return [0.5 * (a + b) for a, b in self.apoios]

    def secoes_padrao(self) -> list[float]:
        """As do V-PRO: eixos dos apoios e doze avos de cada vão (V1: 15; 98,3; 181,7; ...; 515; ...; 1015, as
        13 linhas das tabelas de resultados do V-PRO)."""
        xs = []
        for e0, e1 in zip(self.eixos, self.eixos[1:]):
            xs += [e0 + (e1 - e0) * i / 12.0 for i in range(12)]
        return [round(x, 1) for x in xs] + [round(self.eixos[-1], 1)]


def _mpp_do_modelo(m: ef.Modelo, area_cm2: float, x0: float, xs: np.ndarray) -> np.ndarray:
    pp = 2.5 * area_cm2 / 1e4                                           # tf/m (γc = 25 kN/m³)
    mm = ef.Modelo([ef.Tramo(t.vao, pp, 0.0) for t in m.tramos], m.ext, [], [], m.pilares, m.i_viga)
    eg, _ = ef._casos(mm)
    return KN_TF * np.interp((xs - x0) / 100.0, np.array(eg.x), np.array(eg.m), left=0.0, right=0.0)


def viga_avulsa(nome: str, vao: float, pilar_esq: float, pilar_dir: float, bw: float, h: float, fck: float,
                mg: float, mq: float, vg: float | None = None, vq: float | None = None) -> VigaVPro:
    """Viga biapoiada avulsa (pedido do Eng. Rodrigo, 05/12/2026 18h31 Cuiabá): `vao` entre os eixos dos pilares
    (cm), larguras dos pilares (cm), seção bw × h (cm), Mg e Mq máximos (kN·m) e Vg e Vq máximos (kN; sem eles,
    os da carga uniforme do mesmo M: V = 4·M/ℓ). M ao longo do vão parabólico e V linear (carga uniforme)."""
    if not (vao > 0 and pilar_esq > 0 and pilar_dir > 0 and bw > 0 and h > 0 and fck > 0):
        raise ErroVPro("Vão, pilares, bw, h e fck devem ser positivos.")
    L = vao / 100.0
    vg = 4.0 * mg / L if vg is None else vg
    vq = 4.0 * mq / L if vq is None else vq
    e0 = pilar_esq / 2.0
    comp = pilar_esq / 2.0 + vao + pilar_dir / 2.0
    xs = np.linspace(0.0, comp, int(math.ceil(comp / 5.0)) + 1)
    t = np.clip((xs - e0) / vao, 0.0, 1.0)
    forma_m = 4.0 * t * (1.0 - t)
    forma_v = 1.0 - 2.0 * t                 # dentro dos pilares, o V da face (o V-PRO desenha de ponta a ponta)
    sec = fx.secao(bw, h)
    m = ef.Modelo([ef.Tramo(L, 0.0, 0.0)], (ef.SIMPLES, ef.SIMPLES), [], [])
    v = VigaVPro(nome, comp, [(0.0, pilar_esq), (comp - pilar_dir, comp)], sec, fck, m, xs, mg * forma_m,
                 mq * forma_m, vg * forma_v, vq * forma_v, _mpp_do_modelo(m, sec.area, e0, xs),
                 s_inicio=-e0 / 100.0)          # s = 0 no eixo do 1º pilar, como o eixo das vigas do modelo
    v.cabos = [cabo_padrao(v)]
    v.secoes = v.secoes_padrao()
    return v


def viga_do_modelo(entrada, prot) -> VigaVPro:
    """A viga marcada como protendida no modelador, já processada no global (`vigas.processamento.VigaProcessada`:
    `entrada` e `protensao` = `processamento.ProtensaoDaViga`). Geometria idêntica à do modelo (apoios, faces,
    seção) e esforços por natureza (G e Q, os que o processamento das protendidas já separou): no ELU os do pórtico
    espacial, quando a viga foi calculada com ele, e no ELS os da grelha (D-2530; o V-PRO também tem os dois)."""
    s0 = entrada.s_inicio
    comp = (entrada.s_fim - s0) * 100.0
    apoios = [((a.s0 - s0) * 100.0, (a.s1 - s0) * 100.0) for a in sorted(entrada.apoios, key=lambda a: a.s0)]
    xs = np.linspace(0.0, comp, int(math.ceil(comp / 5.0)) + 1)
    s = s0 + xs / 100.0

    def por_natureza(esforco) -> dict:
        series = {"G": (np.zeros(len(xs)), np.zeros(len(xs))), "Q": (np.zeros(len(xs)), np.zeros(len(xs)))}
        for d in esforco.diagramas:
            if d.nome in series:
                mm = np.array([d.valor("m", si) for si in s])
                vv = np.array([d.valor("v", si) for si in s])
                # fora do diagrama (do eixo do apoio extremo à ponta da viga) vale o da ponta dele: com zero, a leitura no
                # eixo saía a média entre os dois lados (V6 da obra-padrão: −82 em vez de −209 kN·m, D-2530)
                antes, depois = s < d.x[0], s > d.x[-1]
                for y, k in ((mm, "m"), (vv, "v")):
                    y[antes] = d.valor(k, d.x[0], "dir")
                    y[depois] = d.valor(k, d.x[-1], "esq")
                series[d.nome] = (mm, vv)
        return series
    grelha = por_natureza(prot.esforco_natureza)
    do_elu = getattr(prot, "natureza_elu", None)
    series = grelha if do_elu is None else por_natureza(do_elu)
    x_no0 = (prot.s_origem - s0) * 100.0
    sec = prot.secao
    v = VigaVPro(entrada.nome, comp, apoios, sec, prot.fck, prot.modelo, xs, series["G"][0], series["Q"][0],
                 series["G"][1], series["Q"][1], _mpp_do_modelo(prot.modelo, sec.area, x_no0, xs), "modelo", s0)
    if do_elu is not None:
        v.mg_els, v.mq_els = grelha["G"][0], grelha["Q"][0]
    if prot.moveis:                       # D-4224: a carga concentrada do piso, no sentido em que ela agrava em cada seção
        def somar(g, q, maior, menor):
            return q + np.where(g + q >= 0.0, np.maximum(maior, 0.0), np.minimum(menor, 0.0))
        for k, onde in (("m", ("mg", "mq")), ("v", ("vg", "vq"))):
            y = np.array([[d.valor(k, min(max(si, d.x[0]), d.x[-1])) for si in s] for d in prot.moveis])
            setattr(v, onde[1], somar(getattr(v, onde[0]), getattr(v, onde[1]), y.max(axis=0), y.min(axis=0)))
        cg = prot.dimensionamento.cg
        if cg.movel is not None and v.mq_els is not None:
            v.mq_els = somar(v.mg_els, v.mq_els, *(np.interp(s - prot.s_origem, cg.x, y, left=0.0, right=0.0) for y in cg.movel))
    v.cabos = [cabo_padrao(v, n=max(1, int(prot.dimensionamento.n)))]
    v.secoes = v.secoes_padrao()
    return v


# ---------------------------------------------------------------------------------------------- resultado
@dataclass
class ResultadoVPro:
    viga: VigaVPro
    par: pc.Parametros
    x: np.ndarray                    # cm, a grade de cálculo
    p0: np.ndarray                   # kN, soma dos cabos
    pinf: np.ndarray
    z: np.ndarray                    # cm do fundo, resultante dos cabos (P∞)
    ep: np.ndarray                   # cm, abaixo do centroide +
    mp0_iso: np.ndarray              # kN·m
    mpinf_iso: np.ndarray
    mp0_hip: np.ndarray
    mpinf_hip: np.ndarray
    tensoes: dict                    # res → (σ topo, σ fundo) envoltória [(máx, mín) de cada fibra]
    limites: dict                    # res → (tração fundo, tração topo, compressão, critério)
    md: tuple                        # (Md máx, Md mín) kN·m
    as_inf: np.ndarray               # cm², ELU
    as_sup: np.ndarray
    xln: np.ndarray                  # cm
    mrd: np.ndarray                  # kN·m (da face que governa)
    ato: dict                        # γp·P0, γp·Mp0, Ms, σi, σs, Rtd, As,inf, As,sup
    cortante: dict                   # vsd, vpd, vrd2, m0, msd_max, vc0, vc, asw
    perdas_cabos: dict               # nome → pc.Perdas
    avisos: list[str] = field(default_factory=list)
    esforcos: dict = field(default_factory=dict)   # mg, mq_max, mq_min, vg, vq, mpp na grade (kN·m, kN)
    etapas_ato: list = field(default_factory=list)  # (γp·P0, γp·Mp0 iso, γp·Mp0 hip, Ms) de cada etapa
    tensoes_caso: dict = field(default_factory=dict)  # res → [(σ topo, σ fundo) de cada caso ou etapa]
    flexao_face: dict = field(default_factory=dict)   # "inf"/"sup" → (xLN cm, MRd kN·m ≥ 0) de cada face

    def componentes(self, x: float, res: str, caso: int = 0) -> dict:
        """As parcelas do quadro «Tensão = P/Ac + Mp/W + Ms/W» do V-PRO numa seção (x cm): `res` ELS-D, ELS-F ou
        ELS-ATO; `caso` 0 = com a variável que traciona embaixo (Mq máx), 1 = a outra (Mq mín) ou o número da etapa
        no ato. P em kN (compressão +), momentos em kN·m, tensões em MPa (compressão −)."""
        def f(a):
            return float(np.interp(x, self.x, a))
        sp = pc.SecaoProt(self.viga.secao)
        e = self.esforcos
        if res == "ELS-ATO":
            k = min(caso, len(self.etapas_ato) - 1)
            gp0, m_iso, m_hip, ms = (f(a) for a in self.etapas_ato[k][:4])
            ns = f(self.etapas_ato[k][4]) if len(self.etapas_ato[k]) > 4 else 0.0
            P = gp0
        else:
            psi = self.par.psi2 if res == "ELS-D" else self.par.psi1
            P, m_iso, m_hip = f(self.pinf), f(self.mpinf_iso), f(self.mpinf_hip)
            ms = f(e["mg_els"]) + psi * f(e["mqe_max" if caso == 0 else "mqe_min"])
            ns = f(e["n_els"])
        A, Wi, Ws = sp.area, sp.w_inf, sp.w_sup
        mp = m_iso + m_hip
        pn = P + ns
        return {"P_iso": P, "P_hiper": 0.0, "P": -P, "Ns": -ns, "Mp_iso": m_iso, "Mp_hiper": m_hip, "Ms": ms,
                "Ac": A / 1e4, "Wi": Wi / 1e6, "Ws": Ws / 1e6,
                "P/Ac": -pn / A * 10.0,
                "Mp/W": (-mp * 1000.0 / Ws, mp * 1000.0 / Wi),       # (topo, fundo) MPa
                "Ms/W": (-ms * 1000.0 / Ws, ms * 1000.0 / Wi),
                "sigma": (-pn / A * 10.0 - (mp + ms) * 1000.0 / Ws, -pn / A * 10.0 + (mp + ms) * 1000.0 / Wi)}

    def na_secao(self, x: float) -> dict:
        """Os valores das tabelas do V-PRO numa seção (interpolação linear na grade)."""
        def f(a):
            return float(np.interp(x, self.x, a))
        sai = {"x": x, "ep": f(self.ep), "P0": f(self.p0), "Pinf": f(self.pinf), "MP0": f(self.mp0_iso),
               "MPinf": f(self.mpinf_iso), "MP0_hip": f(self.mp0_hip), "MPinf_hip": f(self.mpinf_hip),
               "Msd_max": f(self.md[0]), "Msd_min": f(self.md[1]), "As_inf": f(self.as_inf),
               "As_sup": f(self.as_sup), "xLN": f(self.xln), "MRd": f(self.mrd)}
        if self.flexao_face:
            # como as tabelas do V-PRO: Msd de cada face só com a parte que a traciona (0 no resto)
            sai["Msd_inf"], sai["Msd_sup"] = max(sai["Msd_max"], 0.0), max(-sai["Msd_min"], 0.0)
            for nome in ("inf", "sup"):
                sai[f"xLN_{nome}"] = f(self.flexao_face[nome][0])
                sai[f"MRd_{nome}"] = f(self.flexao_face[nome][1])
        for res, (top, fun) in self.tensoes.items():
            sai[res] = {"sigma_s_max": f(top[0]), "sigma_s_min": f(top[1]), "sigma_i_max": f(fun[0]),
                        "sigma_i_min": f(fun[1])}
        sai["ATO"] = {k: f(v) for k, v in self.ato.items()}
        sai["CORT"] = {k: (f(v) if isinstance(v, np.ndarray) else float(v)) for k, v in self.cortante.items()}
        return sai

    @property
    def secoes(self) -> list[dict]:
        return [self.na_secao(x) for x in self.viga.secoes]

    # ---- o que o detalhamento da passiva do Estructo lê (`processamento.esforco_equivalente`)
    @property
    def as_elu_inf(self):
        return self.as_inf

    @property
    def as_elu_sup(self):
        return self.as_sup

    @property
    def as_ato_inf(self):
        return self.ato["As_inf"]

    @property
    def as_ato_sup(self):
        return self.ato["As_sup"]

    @property
    def ok_servico(self) -> bool:
        return all(ok for _r, ok in self.verificacoes())

    def verificacoes(self) -> list[tuple[str, bool]]:
        sai = []
        for res, (top, fun) in self.tensoes.items():
            li, ls, lc, _crit = self.limites[res]
            ok_t = (li is None or float(np.max(fun[0])) <= li + 1e-6) and (ls is None or
                                                                            float(np.max(top[0])) <= ls + 1e-6)
            ok_c = min(float(np.min(fun[1])), float(np.min(top[1]))) >= lc - 1e-6
            sai.append((res, ok_t and ok_c))
        w = els_w(self)                         # 17.3.3.2 (item ELS-W da árvore em vermelho se passar do limite)
        sai.append(("ELS-W", max(float(np.max(w["inf"])), float(np.max(w["sup"]))) <= w["lim"] + 1e-9))
        sai.append(("Cisalhamento", float(np.max(self.cortante["vsd"])) <= self.cortante["vrd2"] + 1e-6))
        return sai


def _grade(viga: VigaVPro) -> np.ndarray:
    xs = set(np.round(np.linspace(0.0, viga.comprimento, int(math.ceil(viga.comprimento / 5.0)) + 1), 6))
    xs |= {round(e, 6) for e in viga.eixos} | {round(x, 6) for x in viga.secoes}
    for c in viga.cabos:
        xs |= {round(p.x, 6) for p in c.elevacao}
    return np.array(sorted(xs))


class _Tr:
    """O cabo para `pc.perdas` (pontos() em m do modelo do VigaCalc e z em cm)."""

    def __init__(self, cabo: Cabo, x0: float):
        n = max(int(math.ceil((cabo.x1 - cabo.x0) / 5.0)), 8)
        self.xc = np.linspace(cabo.x0, cabo.x1, n + 1)
        self.zc = np.array([cabo.z(x) for x in self.xc])
        self.x0 = x0

    def pontos(self):
        return (self.xc - self.x0) / 100.0, self.zc


@dataclass
class _Cg:
    x: np.ndarray
    mpp: np.ndarray
    mg_dif: np.ndarray | None = None     # toda a carga permanente: σc,p0g das perdas progressivas (V-PRO, VP.7)


def calcular(viga: VigaVPro, par: pc.Parametros | None = None) -> ResultadoVPro:
    from estructo.vigas import els
    par = parametros_vpro() if par is None else par
    sec, fck = viga.secao, viga.fck
    sp = pc.SecaoProt(sec)
    if not viga.cabos:
        raise ErroVPro("A viga não tem cabos.")
    nomes = [c.nome for c in viga.cabos]
    if len(set(nomes)) != len(nomes):
        raise ErroVPro("Dois cabos com o mesmo nome.")
    for c in viga.cabos:
        c.validar(sec.h)
    m = viga.modelo
    x0 = viga.eixos[0] if m.ext[0] != ef.LIVRE else 0.0     # cm do nó 0 do modelo
    xs = _grade(viga)
    xm = (xs - x0) / 100.0
    mg = np.interp(xs, viga.x, viga.mg)
    mq = np.interp(xs, viga.x, viga.mq)
    vg = np.interp(xs, viga.x, viga.vg)
    vq = np.interp(xs, viga.x, viga.vq)
    mpp = np.interp(xs, viga.x, viga.mpp)
    mq_max, mq_min = np.maximum(mq, 0.0), np.minimum(mq, 0.0)

    def _ou(a, padrao):
        return padrao if a is None else np.interp(xs, viga.x, a)

    zero = np.zeros(len(xs))
    n_elu = _ou(viga.n, zero)
    n_pp = _ou(viga.n_pp, zero)
    mg_els = _ou(viga.mg_els, mg)
    mq_els = _ou(viga.mq_els, mq)
    n_els = _ou(viga.n_els, n_elu)
    mqe_max, mqe_min = np.maximum(mq_els, 0.0), np.minimum(mq_els, 0.0)

    # etapa de cada cabo: a primeira que o lista (a 1ª etapa sem lista = todos)
    etapas = viga.etapas or [Etapa()]
    etapa_do_cabo = {}
    for j, et in enumerate(etapas):
        for c in viga.cabos:
            if c.nome not in etapa_do_cabo and (c.nome in et.cabos or (j == 0 and not et.cabos)):
                etapa_do_cabo[c.nome] = j
    for c in viga.cabos:
        etapa_do_cabo.setdefault(c.nome, 0)
    mod28 = els.modulo(fck, par.agregado)

    p0, pinf = np.zeros(len(xs)), np.zeros(len(xs))
    m0_iso, minf_iso = np.zeros(len(xs)), np.zeros(len(xs))
    p0_etapa = [np.zeros(len(xs)) for _ in etapas]
    m0_etapa = [np.zeros(len(xs)) for _ in etapas]
    etapas_ato = []
    perdas_cabos = {}
    sigma_pinf, area_p = [], 0.0
    for c in viga.cabos:
        j = etapa_do_cabo[c.nome]
        et = etapas[j]
        fckj = fck * et.fck / 100.0
        eci_j = els.modulo(fckj, par.agregado).eci
        par_c = replace(par, ap=c.area, fptk=c.fptk, fpyk=0.9 * c.fptk, ativa=PROTENSAO[c.protensao], fckj=fckj)
        tr = _Tr(c, x0)
        cg = _Cg(tr.pontos()[0], np.interp(tr.xc, xs, mpp) * et.pp / 100.0, np.interp(tr.xc, xs, mg_els))
        pd = pc.perdas(tr, sp, par_c, c.n, cg, eci_j, mod28.eci)
        perdas_cabos[c.nome] = pd
        dentro = (xs >= c.x0 - 1e-9) & (xs <= c.x1 + 1e-9)
        p0_c = np.where(dentro, c.n * np.interp(xs, tr.xc, pd.p_0), 0.0)
        pi_c = np.where(dentro, c.n * np.interp(xs, tr.xc, pd.p_inf), 0.0)
        e_c = (sp.yb - np.array([c.z(x) for x in xs])) / 100.0           # m
        p0 += p0_c
        pinf += pi_c
        m0_iso += -p0_c * e_c
        minf_iso += -pi_c * e_c
        for k in range(j, len(etapas)):
            p0_etapa[k] += p0_c
            m0_etapa[k] += -p0_c * e_c
        sigma_pinf.append(float(np.mean(pd.p_inf)) / c.area * 10.0)
        area_p += c.n * c.area
    with np.errstate(invalid="ignore", divide="ignore"):
        ep = np.where(pinf > 0, -minf_iso / np.where(pinf > 0, pinf, 1.0) * 100.0, 0.0)
    z = sp.yb - ep

    # hiperestático de protensão (o mesmo do VigaCalc: viga contínua com a curvatura livre M1/EI)
    ei = mod28.ecs * 1000.0 * sp.inercia / 1e8
    molas = (m.mola(0), m.mola(m.n))

    def hiper(m1):
        _, rv, rm = pc._fe(m.nos, m.ext, molas, xm, m1, ei)
        return pc._momento_reacoes(xm, rv, rm)

    m0_hip, minf_hip = hiper(m0_iso), hiper(minf_iso)
    mp_inf = minf_iso + minf_hip

    # tensões em serviço (P∞) e no ato (γp·P0 de cada etapa com o PP da etapa)
    tensoes, limites, tensoes_caso = {}, {}, {}
    for res, combo in COMBO_DO_RES.items():
        par_l = replace(par, fckj=fck * etapas[0].fck / 100.0)
        limites[res] = pc._limites(par_l, sp, fck, combo)
        if combo == "ato":
            cands = []
            for k, et in enumerate(etapas):
                mh = hiper(m0_etapa[k])
                g = par.gama_p_ato
                cands.append(pc._tensoes(sp, g * p0_etapa[k] + n_pp * et.pp / 100.0,
                                         g * (m0_etapa[k] + mh) + mpp * et.pp / 100.0))
        else:
            # V-PRO (VP.7, conferido à mão no 0003_VPR.DAT da V1): P∞ sem γp, M e N do pórtico do ELS, o normal
            # somado à protensão como compressão no centroide
            psi = {"qp": par.psi2, "freq": par.psi1}[combo]
            cands = [pc._tensoes(sp, pinf + n_els, mg_els + psi * mqe_max + mp_inf),
                     pc._tensoes(sp, pinf + n_els, mg_els + psi * mqe_min + mp_inf)]
        fun = np.array([c_[0] for c_ in cands])
        top = np.array([c_[1] for c_ in cands])
        tensoes[res] = ((top.max(0), top.min(0)), (fun.max(0), fun.min(0)))
        tensoes_caso[res] = [(c_[1], c_[0]) for c_ in cands]

    # ELU de flexão (17.2.2), como `_completar_elu` do VigaCalc
    gf = pm.PADRAO.gama_f
    md_max = np.where(mg > 0, gf, 1.0) * mg + gf * mq_max + \
        np.where(minf_hip > 0, par.gama_p_hip_desf, par.gama_p_hip_fav) * minf_hip
    md_min = np.where(mg < 0, gf, 1.0) * mg + gf * mq_min + \
        np.where(minf_hip < 0, par.gama_p_hip_desf, par.gama_p_hip_fav) * minf_hip
    # VP.7 (D-898): como o V-PRO (0003_VPR.DAT da V1: MRd 162,57 kN·m, xLN 12,73 cm no meio), a ativa não aderente
    # entra no ELU com a força P∞ da seção, SEM o acréscimo Δσp de 17.2.2 (hipótese mais conservadora que a norma), e
    # o normal do pórtico entra como γf·N no centroide
    conc = fx.concreto(fck)
    nd = gf * n_elu
    as_i, as_s = np.zeros(len(xs)), np.zeros(len(xs))
    xln, mrd = np.zeros(len(xs)), np.zeros(len(xs))
    face = {"inf": (np.zeros(len(xs)), np.zeros(len(xs))), "sup": (np.zeros(len(xs)), np.zeros(len(xs)))}
    for i in range(len(xs)):
        np_i = float(pinf[i])
        positivo = md_max[i] >= -md_min[i]
        md = md_max[i] if positivo else md_min[i]
        # cabo no centroide ou do lado comprimido: a protensão só comprime a seção (efeito favorável, γp = 0,9 de
        # 11.7.1). Hipótese conservadora (D-898): no apoio da V1 dá As,sup 0,90 cm² × 0,795 do V-PRO; com γp = 1,0
        # daria 0,50 cm², contra a segurança
        np_inf = np_i if z[i] < sp.yb - 1e-6 else par.gama_p_hip_fav * np_i
        np_sup = np_i if z[i] > sp.yb + 1e-6 else par.gama_p_hip_fav * np_i
        if md_max[i] > 1e-6:
            as_i[i] = _as_elu(sp, conc, par, True, z[i], np_inf, nd[i], md_max[i])
        if md_min[i] < -1e-6:
            as_s[i] = _as_elu(sp, conc, par, False, z[i], np_sup, nd[i], -md_min[i])
        # as duas tabelas do V-PRO (As,inf e As,sup) têm cada uma o seu xLN e o seu MRd
        for nome, pos, a_, np_f in (("inf", True, as_i[i], np_inf), ("sup", False, as_s[i], np_sup)):
            face[nome][0][i], face[nome][1][i] = _mrd(sp, conc, par, pos, z[i], np_f, a_, nd[i])
        xln[i], mrd[i] = face["inf" if positivo else "sup"][0][i], face["inf" if positivo else "sup"][1][i]
        if md < 0:
            mrd[i] = -mrd[i]

    # ELU-ATO (17.2.4.3.2): a etapa que pede mais
    ato = {"gP0": np.zeros(len(xs)), "gMp0": np.zeros(len(xs)), "Ms": np.zeros(len(xs)), "sigma_i": np.zeros(len(xs)),
           "sigma_s": np.zeros(len(xs)), "Rtd": np.zeros(len(xs)), "As_inf": np.zeros(len(xs)),
           "As_sup": np.zeros(len(xs))}
    for k, et in enumerate(etapas):
        g = par.gama_p_ato
        mh = hiper(m0_etapa[k])
        ms = mpp * et.pp / 100.0
        ns = n_pp * et.pp / 100.0
        etapas_ato.append((g * p0_etapa[k], g * m0_etapa[k], g * mh, ms, ns))
        si, ss = pc._tensoes(sp, g * p0_etapa[k] + ns, g * (m0_etapa[k] + mh) + ms)
        a_i, a_s = pc.armadura_ato(sp, si, ss, par.sigma_s_ato)
        mais = (a_i + a_s) >= (ato["As_inf"] + ato["As_sup"]) - 1e-12
        for chave, val in (("gP0", g * p0_etapa[k]), ("gMp0", g * (m0_etapa[k] + mh)), ("Ms", ms), ("sigma_i", si),
                           ("sigma_s", ss), ("Rtd", (a_i + a_s) * par.sigma_s_ato / 10.0), ("As_inf", a_i),
                           ("As_sup", a_s)):
            ato[chave] = np.where(mais, val, ato[chave])

    cortante = _cortante(viga, sp, conc, par, xs, vg, vq, mp_inf, md_max, md_min, minf_iso, pinf)
    return ResultadoVPro(viga, par, xs, p0, pinf, z, ep, m0_iso, minf_iso, m0_hip, minf_hip, tensoes, limites,
                         (md_max, md_min), as_i, as_s, xln, mrd, ato, cortante, perdas_cabos,
                         esforcos={"mg": mg, "mq_max": mq_max, "mq_min": mq_min, "vg": vg, "vq": vq, "mpp": mpp,
                                   "mg_els": mg_els, "mqe_max": mqe_max, "mqe_min": mqe_min, "n": n_elu,
                                   "n_els": n_els, "n_pp": n_pp},
                         etapas_ato=etapas_ato, tensoes_caso=tensoes_caso, flexao_face=face)


def _mrd(sp, conc, par, positivo: bool, z: float, np_: float, as_: float, nd: float = 0.0) -> tuple[float, float]:
    """(xLN cm, MRd kN·m) da seção com a ativa (força np_ kN), a passiva as_ (cm², fyd) e o normal nd (kN, compressão
    +, no centroide), bloco retangular (17.2.2 e 17.2.3): Rc = Np + As·fyd + Nd; MRd = momento das forças internas
    em torno do centroide (o normal no centroide não dá momento)."""
    h = sp.h
    fyd = par.fyk / 1.15 / 10.0
    t = np_ + as_ * fyd + nd
    if t <= 0:
        return 0.0, 0.0
    dp = (h - z) if positivo else z                  # da fibra comprimida
    d = h - par.dl
    yg = sp.yt if positivo else sp.yb                 # centroide, da fibra comprimida
    lo, hi = 1e-6, h / conc.lam
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if fx.bloco(mid, sp.sec, positivo, conc).rc < t else (lo, mid)
    b = fx.bloco(hi, sp.sec, positivo, conc)
    return hi, (b.rc * (yg - b.z_c) + np_ * (dp - yg) + as_ * fyd * (d - yg)) / 100.0


def _as_elu(sp, conc, par, positivo: bool, z: float, np_: float, nd: float, m: float) -> float:
    """Menor passiva (cm²) na face tracionada que leva o MRd de `_mrd` a m (kN·m, valor absoluto)."""
    if _mrd(sp, conc, par, positivo, z, np_, 0.0, nd)[1] >= m:
        return 0.0
    lo, hi = 0.0, 1.0
    while _mrd(sp, conc, par, positivo, z, np_, hi, nd)[1] < m:
        hi *= 2.0
        if hi > 1e4:
            return math.inf
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if _mrd(sp, conc, par, positivo, z, np_, mid, nd)[1] < m else (lo, mid)
    return hi


def _cortante(viga, sp, conc, par, xs, vg, vq, mp_inf, md_max, md_min, m_iso, pinf) -> dict:
    """Cortante no ELU (17.4), como `_cortante` do VigaCalc: VSd com a componente da protensão Vpd = dMp/dx (γp 0,9
    ou 1,2), Vc0 e Vc pela flexo-compressão (17.4.2.2 b, M0 com γp = 0,9), VRd2 (17.4.2.2 a), Asw/s (Modelo I)."""
    gf = pm.PADRAO.gama_f
    bw, d = sp.sec.bw, sp.h - par.dl
    vp = np.gradient(mp_inf, xs / 100.0)
    cands = []
    for vq_ in (np.maximum(vq, 0.0), np.minimum(vq, 0.0)):
        for g in (gf, 1.0):
            vext = g * vg + gf * vq_
            gp = np.where(np.sign(vp) == np.sign(vext), par.gama_p_hip_desf, par.gama_p_hip_fav)
            cands.append((np.abs(vext + gp * vp), gp * vp, vext))
    i_max = np.argmax(np.array([c[0] for c in cands]), axis=0)
    vsd = np.array([cands[k][0][i] for i, k in enumerate(i_max)])
    vpd = np.array([cands[k][1][i] for i, k in enumerate(i_max)])
    vsd_ext = gf * (vg + vq)               # só as cargas, a combinação de ELU (coluna Vsd do V-PRO: 1,4·G + 1,4·Q)
    fctd = 0.7 * conc.fctm / pm.PADRAO.gama_c / 10.0
    vc0 = 0.6 * fctd * bw * d
    vrd2 = 0.27 * (1.0 - viga.fck / 250.0) * conc.fcd * bw * d
    # M0: momento que anula a tensão da protensão (0,9·P∞, isostático + hiperestático) na borda tracionada pelo Md
    W_i, W_s = sp.w_inf, sp.w_sup
    s_inf = -pinf / sp.area + (mp_inf * 100.0) / W_i                      # kN/cm²
    s_sup = -pinf / sp.area - (mp_inf * 100.0) / W_s
    positivo = md_max >= -md_min
    m0 = 0.9 * np.where(positivo, -s_inf * W_i, -s_sup * W_s) / 100.0       # kN·m
    m = viga.modelo
    x0 = viga.eixos[0] if m.ext[0] != ef.LIVRE else 0.0
    msd_max = np.zeros(len(xs))
    for k in range(m.n):
        a, b = x0 + m.nos[k] * 100.0, x0 + m.nos[k + 1] * 100.0
        sel = (xs >= a - 1e-6) & (xs <= b + 1e-6)
        if k == 0:
            sel |= xs < a
        if k == m.n - 1:
            sel |= xs > b
        mp = max(float(np.max(md_max[sel])), 1e-9)
        mn = max(float(-np.min(md_min[sel])), 1e-9)
        msd_max = np.where(sel, np.where(positivo, mp, mn), msd_max)
    # como o V-PRO (V1: M0 = 9,48 e Vc = 17,45 tf em todas as seções do vão): M0 de cada vão é o da seção do Msd,max
    for k in range(m.n):
        a, b = x0 + m.nos[k] * 100.0, x0 + m.nos[k + 1] * 100.0
        sel = (xs >= a - 1e-6) & (xs <= b + 1e-6)
        if k == 0:
            sel |= xs < a
        if k == m.n - 1:
            sel |= xs > b
        for pos in (True, False):
            alvo = sel & (positivo == pos)
            if np.any(alvo):
                i = int(np.argmax(np.where(alvo, md_max if pos else -md_min, -np.inf)))
                m0 = np.where(alvo, m0[i], m0)
    vc = vc0 * np.minimum(1.0 + np.maximum(m0, 0.0) / msd_max, 2.0)
    fywd = par.fywk / 1.15 / 10.0
    asw_min = 0.2 * conc.fctm / par.fywk * bw * 100.0
    asw = np.maximum((vsd - vc) / (0.9 * d * fywd) * 100.0, 0.0)
    return {"vsd": vsd, "vsd_ext": vsd_ext, "vpd": vpd, "vrd2": vrd2, "m0": m0, "msd_max": msd_max, "vc0": np.full(len(xs), vc0),
            "vc": vc, "asw": asw, "asw_min": asw_min}


# ---------------------------------------------------------------------------------------------- grips (VP.3)
# pedido do Eng. Rodrigo (05/12/2026 18h32 Cuiabá): além dos pontos, grips no cabo a cada 1/12 do vão para clicar e
# arrastar; o traçado fica sempre suave e respeita o raio mínimo de curvatura da cordoalha. Raio mínimo padrão de
# 2,5 m (valor usual de catálogo para monocordoalha engraxada Ø12,7/15,2; critério editável, D-897 a confirmar)
R_MIN_PADRAO = 250.0     # cm
Z_MIN = 4.0              # cm, eixo do cabo até a face (o `a_inf`/`a_sup` do VigaCalc)
DIVISOES_GRIP = 12


def grips(viga: VigaVPro) -> list[float]:
    """x (cm) dos grips: 1/12 a 11/12 de cada vão entre eixos e o eixo dos apoios internos."""
    xs = []
    e = viga.eixos
    for k, (e0, e1) in enumerate(zip(e, e[1:])):
        xs += [e0 + (e1 - e0) * i / DIVISOES_GRIP for i in range(1, DIVISOES_GRIP)]
        if k < len(e) - 2:
            xs.append(e1)
    return xs


def _tangentes(xs: list[float], zs: list[float], fixas: dict[int, float]) -> list[float]:
    """Inclinações dz/dx de Fritsch–Carlson (cúbica de Hermite monótona entre pontos: sem ondas além dos pontos,
    inclinação nula nos pontos altos e baixos), com as `fixas` (índice → inclinação) impostas."""
    n = len(xs)
    d = [(zs[i + 1] - zs[i]) / (xs[i + 1] - xs[i]) for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1 = 2 * (xs[i + 1] - xs[i]) + (xs[i] - xs[i - 1])
            w2 = (xs[i + 1] - xs[i]) + 2 * (xs[i] - xs[i - 1])
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])        # média harmônica ponderada
    for i, v in fixas.items():
        m[i] = v
    return m


def raio_minimo(cabo: Cabo, passo: float = 1.0) -> float:
    """Menor raio de curvatura do traçado (cm): R = (1 + z′²)^1,5 / |z″|, por diferenças em passos de 1 cm."""
    xs = np.arange(cabo.x0, cabo.x1 + 1e-9, passo)
    if len(xs) < 3:
        return math.inf
    z = np.array([cabo.z(x) for x in xs])
    z1 = np.gradient(z, xs)
    z2 = np.gradient(z1, xs)
    with np.errstate(divide="ignore"):
        r = (1.0 + z1 * z1) ** 1.5 / np.abs(z2)
    # a quebra de curvatura nos pontos (Hermite só tem z′ contínua) não é dobra: o raio é o dos trechos
    return float(np.min(r[1:-1]))


def com_grips(cabo: Cabo, viga: VigaVPro) -> Cabo:
    """O cabo redesenhado pelos grips: pontas e trechos retos das ancoragens mantidos, grips com o z atual."""
    pts = cabo.elevacao
    ini = [pts[0]] + ([pts[1]] if len(pts) > 2 and abs(pts[1].z - pts[0].z) < 1e-9 else [])
    fim = ([pts[-2]] if len(pts) > 2 and abs(pts[-2].z - pts[-1].z) < 1e-9 else []) + [pts[-1]]
    a, b = ini[-1].x, fim[0].x
    meio = [x for x in grips(viga) if a + 1e-6 < x < b - 1e-6]
    xs = [p.x for p in ini] + meio + [p.x for p in fim]
    zs = [p.z for p in ini] + [cabo.z(x) for x in meio] + [p.z for p in fim]
    return _suave(cabo, xs, zs, len(ini), len(fim))


def _suave(cabo: Cabo, xs, zs, n_ini: int, n_fim: int) -> Cabo:
    fixas = {i: 0.0 for i in range(n_ini)} | {len(xs) - 1 - i: 0.0 for i in range(n_fim)}
    m = _tangentes(list(xs), list(zs), fixas)
    pts = [Ponto(x, z, math.degrees(math.atan(t))) for x, z, t in zip(xs, zs, m)]
    return Cabo(cabo.nome, cabo.n, cabo.cordoalha, cabo.protensao, cabo.placas, pts)


def _pontas_retas(xs, zs) -> tuple[int, int]:
    """Quantos pontos fixos (trecho reto da ancoragem) há em cada ponta do traçado pelos grips."""
    n_ini = 2 if len(xs) > 3 and abs(zs[1] - zs[0]) < 1e-9 else 1
    n_fim = 2 if len(xs) > 3 and abs(zs[-2] - zs[-1]) < 1e-9 else 1
    return n_ini, n_fim


def _impor(base: Cabo, viga: VigaVPro, indices: list[int], z_novo: float, r_min: float, cobrimento: float,
           n_ini: int, n_fim: int) -> Cabo:
    """Os pontos `indices` do traçado pelos grips levados a `z_novo`, suave, dentro da viga e com R ≥ `r_min`: se o
    raio ficaria abaixo, os pontos param no z mais perto do pedido que ainda o respeita."""
    xs = [p.x for p in base.elevacao]
    zs = [p.z for p in base.elevacao]
    # nunca além da viga (Eng. Rodrigo, 05/12/2026 18h33): o eixo do cabo fica a `cobrimento` das faces; a Hermite
    # monótona não passa dos pontos, então o cabo inteiro fica dentro
    alvo = min(max(z_novo, cobrimento), viga.secao.h - cobrimento)

    def com(f):
        zz = list(zs)
        for i in indices:
            zz[i] = zs[i] + f * (alvo - zs[i])
        return _suave(base, xs, zz, n_ini, n_fim)

    novo = com(1.0)
    if raio_minimo(novo) >= r_min - 1e-6:
        return novo
    lo, hi = 0.0, 1.0                     # fração do caminho z0 → alvo que ainda respeita o raio
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if raio_minimo(com(mid)) >= r_min - 1e-6 else (lo, mid)
    return com(lo)


def arrastar_grip(cabo: Cabo, viga: VigaVPro, x_grip: float, z_novo: float, r_min: float = R_MIN_PADRAO,
                  cobrimento: float = Z_MIN) -> Cabo:
    """Arrasta o grip em `x_grip` para `z_novo` (cm do fundo). O traçado continua suave (Hermite monótona) e, se
    o raio ficaria abaixo de `r_min`, o grip para no z mais próximo do pedido que ainda o respeita. Os grips só se
    mostram com o cabo selecionado (tela)."""
    base = com_grips(cabo, viga)
    xs = [p.x for p in base.elevacao]
    zs = [p.z for p in base.elevacao]
    try:
        i = next(j for j, x in enumerate(xs) if abs(x - x_grip) < 0.5)
    except StopIteration:
        raise ErroVPro(f"Não há grip em x = {x_grip:.1f} cm.") from None
    n_ini, n_fim = _pontas_retas(xs, zs)
    n_ini = n_ini if xs[n_ini - 1] < x_grip else 1
    n_fim = n_fim if xs[-n_fim] > x_grip else 1
    if i < n_ini or i > len(xs) - 1 - n_fim:
        raise ErroVPro("O trecho reto da ancoragem não se arrasta pelos grips.")
    return _impor(base, viga, [i], z_novo, r_min, cobrimento, n_ini, n_fim)


def elevar_ponto(cabo: Cabo, viga: VigaVPro, x: float, z_novo: float, r_min: float = R_MIN_PADRAO,
                 cobrimento: float = Z_MIN) -> Cabo:
    """«Elevação do cabo» do editor (como no FNSvigas): o grip mais perto de `x` (cm da face externa do 1º apoio) vai
    a `z_novo`, pelas mesmas regras do arrasto (suave, dentro da viga, raio mínimo)."""
    base = com_grips(cabo, viga)
    xs = [p.x for p in base.elevacao]
    n_ini, n_fim = _pontas_retas(xs, [p.z for p in base.elevacao])
    livres = xs[n_ini:len(xs) - n_fim]
    if not livres:
        raise ErroVPro("O cabo não tem grips para editar.")
    return arrastar_grip(cabo, viga, min(livres, key=lambda g: abs(g - x)), z_novo, r_min, cobrimento)


def trecho_reto(cabo: Cabo, viga: VigaVPro, x1: float, x2: float, z_novo: float, r_min: float = R_MIN_PADRAO,
                cobrimento: float = Z_MIN) -> Cabo:
    """«Trecho reto do cabo» do editor (como no FNSvigas): os grips entre `x1` e `x2` (cm) vão todos a `z_novo`
    (o trecho fica reto entre eles); suave fora dele, dentro da viga e com o raio mínimo."""
    base = com_grips(cabo, viga)
    xs = [p.x for p in base.elevacao]
    n_ini, n_fim = _pontas_retas(xs, [p.z for p in base.elevacao])
    a, b = sorted((x1, x2))
    indices = [i for i in range(n_ini, len(xs) - n_fim) if a - 0.5 <= xs[i] <= b + 0.5]
    if not indices:
        raise ErroVPro("Nenhum grip no trecho escolhido: escolha um trecho maior ao longo do cabo.")
    return _impor(base, viga, indices, z_novo, r_min, cobrimento, n_ini, n_fim)


# ---------------------------------------------------------------------------------------------- passiva (VP.5)
# pedido do Eng. Rodrigo (05/12/2026 18h26): botão que gera o detalhamento da armadura passiva no padrão das passivas
# do Estructo, com a armadura vinda do resultado desta calculadora. O caminho é o da viga protendida do modelo (W.1–W.4,
# `processamento.dimensionamento_da_passiva`): o As da calculadora (ELU com a ativa e o do ato) vira o momento
# equivalente M_eq e passa pelo MESMO `vigas.dimensionamento.dimensionar_viga` e `vigas.armacao.armar_viga`.
@dataclass
class _DimPassiva:
    x: np.ndarray            # m, abscissa s do eixo da viga
    as_elu_inf: np.ndarray
    as_elu_sup: np.ndarray
    as_ato_inf: np.ndarray
    as_ato_sup: np.ndarray
    md: tuple
    as_min: float


@dataclass
class _ProtPassiva:
    dimensionamento: _DimPassiva
    secao: object            # cm, a da calculadora (a de referência da mínima, D-4557)
    fck: float
    ap_total: float          # cm², a soma dos cabos
    s_origem: float = 0.0

    def s(self, x):
        return np.asarray(x, float) + self.s_origem


def area_dos_cabos(res: ResultadoVPro) -> float:
    """cm², a soma dos cabos da viga."""
    return sum(c.n * c.area for c in res.viga.cabos)


def as_minima(res: ResultadoVPro) -> float:
    """Passiva mínima com ativa não aderente, a mesma do VigaCalc: ρs ≥ ρmin − 0,5·ρp ≥ 0,5·ρmin (cm²)."""
    sec = res.viga.secao
    rho_min = pm.rho_min_tabela(res.viga.fck)
    rho_p = area_dos_cabos(res) / sec.area
    return max(rho_min - 0.5 * rho_p, 0.5 * rho_min) * sec.area


def prot_da_passiva(res: ResultadoVPro) -> _ProtPassiva:
    s = res.viga.s_inicio + res.x / 100.0
    d = _DimPassiva(s, res.as_inf, res.as_sup, res.ato["As_inf"], res.ato["As_sup"], res.md, as_minima(res))
    return _ProtPassiva(d, res.viga.secao, res.viga.fck, area_dos_cabos(res))


def entrada_avulsa(viga: VigaVPro):
    """`VigaEntrada` da viga avulsa (s = 0 no eixo do 1º pilar, como as vigas do modelo)."""
    from estructo.vigas import entrada as en
    s0 = viga.s_inicio
    (a0, a1), (b0, b1) = viga.apoios[0], viga.apoios[-1]
    ap1 = en.ApoioViga("P1", en.PILAR, s0 + a0 / 100.0, s0 + a1 / 100.0)
    ap2 = en.ApoioViga("P2", en.PILAR, s0 + b0 / 100.0, s0 + b1 / 100.0)
    vao = en.VaoViga(1, ap1.s1, ap2.s0, ap1, ap2)
    return en.VigaEntrada(viga.nome, viga.nome, viga.secao.bw / 100.0, viga.secao.h / 100.0,
                          (viga.eixos[-1] - viga.eixos[0]) / 100.0, (ap1, ap2), (vao,), protendida=True,
                          eixo=((0.0, 0.0), ((viga.eixos[-1] - viga.eixos[0]) / 100.0, 0.0)))


def esforco_elu(res: ResultadoVPro):
    """`EsforcoViga` de ELU da viga avulsa: o Md máximo e o VSd com o sinal da cortante das cargas."""
    from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga
    v = res.viga
    dentro = (res.x >= v.apoios[0][0] - 1e-9) & (res.x <= v.apoios[-1][1] + 1e-9)
    xs = v.s_inicio + res.x[dentro] / 100.0
    sinal = np.where(res.esforcos["vg"] + res.esforcos["vq"] >= 0.0, 1.0, -1.0)
    d = DiagramaViga("ELU", ELU, tuple(float(x) for x in xs), tuple(float(m) for m in res.md[0][dentro]),
                     tuple(float(vv) for vv in (sinal * res.cortante["vsd"])[dentro]))
    return EsforcoViga(v.nome, SOLVER, (d,), "calculadora de viga protendida (avulsa)")


def detalhar_passiva(res: ResultadoVPro, entrada=None, esforco=None, par=None, edicoes: dict | None = None):
    """(dimensionamento, armação) da passiva no padrão das vigas do Estructo com o As desta calculadora. Viga do
    modelo: `entrada`, o `esforco` de ELU da grelha e os `par` da viga (os do processamento); avulsa: os sintetizados
    aqui. `edicoes`: as edições do editor de armaduras comum das vigas (VP.8, pedido do Eng. Rodrigo, 06/12/2026),
    com os nomes dos campos da `Viga` do modelo: `tipo_estribo`, `bitolas_impostas`, `edicoes_armadura` (juntar,
    agrupar, apagar, inserir, estribos, pele: `vigas.juncao`) e `cortes_extras`, aplicadas como no processamento das
    vigas (`vigas.processamento`). Sem Qt."""
    from estructo.protensao import processamento as pp
    from estructo.vigas import armacao as am
    from estructo.vigas import dimensionamento as dm
    from estructo.vigas import juncao
    e = edicoes or {}
    entrada = entrada_avulsa(res.viga) if entrada is None else entrada
    extras = tuple((float(c["s"]), str(c.get("nome") or "")) for c in e.get("cortes_extras") or ())
    if extras:
        entrada = replace(entrada, cortes_extras=extras)
    esforco = esforco_elu(res) if esforco is None else esforco
    par = dm.ParametrosViga(fck=res.viga.fck) if par is None else replace(par, fck=res.viga.fck)
    dim = pp.dimensionamento_da_passiva(entrada, esforco, prot_da_passiva(res), par)
    par_arm = am.ParametrosArmacao(tipo_estribo=e.get("tipo_estribo") or "Automático",
                                   bitolas_impostas=tuple(sorted((str(k), float(x)) for k, x in
                                                                 (e.get("bitolas_impostas") or {}).items())))
    arm = am.armar_viga(dim, par_arm)
    if e.get("edicoes_armadura"):
        arm, _avisos = juncao.aplicar(arm, dim, e["edicoes_armadura"])
        dim = am.refazer_furos(dim, arm, par_arm)
    return dim, arm


# ---------------------------------------------------------------------------------------------- cabos (VP.6)
# Pedido do Eng. Rodrigo (05/12/2026 18h22 Cuiabá): o detalhamento dos cabos da calculadora IDÊNTICO ao do FNSvigas.
# É o mesmo caminho da viga protendida do modelo (`protensao.cabos`: cabo «calculado» do VigaCalc aberto nas pontas,
# placas, feixes, eixos numerados e cotas pelo `protensao_detalhe`, elevação e cortes pelo `protensao_dxf`), com o
# traçado vindo dos pontos do cabo da calculadora em vez do cabo médio do dimensionamento.
PASSO_PERFIL = 20.0           # cm, pontos do perfil entregue ao detalhe (o mesmo passo de `cabos.cabo_calculado`)


def cabo_para_detalhe(viga: VigaVPro, cabo: Cabo) -> dict:
    """O dicionário do cabo calculado do app (`protensao_tqs.cabo_calculado`): x da face externa do 1º apoio, z do
    fundo, perfil de face a face (trechos retos até as faces nas pontas), nós nos eixos dos apoios."""
    xs = sorted({0.0, viga.comprimento, *np.arange(cabo.x0, cabo.x1, PASSO_PERFIL).tolist(), cabo.x1,
                 *(p.x for p in cabo.elevacao)})
    perfil = [(round(float(x), 2), round(float(cabo.z(min(max(x, cabo.x0), cabo.x1))), 3)) for x in xs]
    m = viga.modelo
    livres = [m.ext[0] == ef.LIVRE, m.ext[1] == ef.LIVRE]
    apoios = [(f"P{i + 1}", round(b - a, 2)) for i, (a, b) in enumerate(viga.apoios)]
    return {"nome": viga.nome, "bw": viga.secao.bw, "h": viga.secao.h, "n": int(cabo.n),
            "comprimento": round(viga.comprimento, 2), "perfil": perfil, "nos": [float(e) for e in viga.eixos],
            "apoios": apoios, "ativa": PROTENSAO[cabo.protensao], "livres": livres, "passiva_dxf": ""}


def ajustes_do_cabo(ajustes: dict | None = None) -> dict:
    """Os ajustes do detalhe de um cabo (os do editor), completos com os padrões do app (`protensao.cabos.ajustes`)."""
    from types import SimpleNamespace

    from estructo.protensao import cabos as cb
    return cb.ajustes(SimpleNamespace(protensao_ajustes=ajustes or {}))


def _dxf_do_cabo(viga: VigaVPro, c: Cabo, a: dict, titulo: str, nomes_apoios: list[str] | None):
    """(documento ezdxf da elevação e dos cortes, DetalheCabos, dicionário do cabo) de um cabo da calculadora, pelo
    mesmo caminho da viga protendida do modelo (`protensao.cabos.documento_dxf`)."""
    from estructo.protensao import cabos as cb
    from estructo.protensao.vigacalc import protensao_dxf as pdxf
    from estructo.protensao.vigacalc import protensao_tqs as ptqs
    d = cabo_para_detalhe(viga, c)
    cabo_tqs, viga_tqs = ptqs.cabo_calculado(d)
    try:
        det = cb.detalhe(cabo_tqs, viga_tqs, a)
    except ValueError as erro:
        raise ErroVPro(f"Cabo {c.nome}: {erro}") from erro
    aj = cb.ped.para_ajustes(a)
    dxf = pdxf.documento(det, cb.gabarito_sem_pilares(viga_tqs.gabarito, viga_tqs.apoios), (), titulo=titulo,
                         ajustes=aj, passiva=None, secao=None)
    cb.pilares_como_na_passiva(dxf, viga_tqs.apoios, nomes_apoios or [n for n, _ in d["apoios"]], aj.escala)
    cb.escalas_h_v(dxf, aj.escala)
    cb.ticks_na_face(dxf, det, aj)
    dxf.cortes_estructo = cb.organizar_cortes(dxf, det, aj, a)
    return dxf, det, d


def _titulo_do_cabo(viga: VigaVPro, c: Cabo) -> str:
    from estructo.protensao import cabos as cb
    return cb.TITULO_ELEVACAO if len(viga.cabos) == 1 else f"{cb.TITULO_ELEVACAO} - {c.nome}"


def _empilhar(doc, dxf, dx: float, y_base: float) -> tuple[float, float, list]:
    """Põe a elevação e os cortes de `dxf` no documento com o topo em `y_base` (m); (dy, y de baixo, objetos)."""
    from estructo.protensao import desenho as pdes
    _n0, prov = pdes.objetos_dos_cabos(dxf, 0.0, 0.0)
    y0, y1 = pdes._limites_y(prov)
    dy = y_base - y1
    niveis, objetos = pdes.objetos_dos_cabos(dxf, dx, dy)
    existentes = {n.numero for n in doc.niveis}
    doc.niveis += [n for n in niveis if n.numero not in existentes]
    doc.objetos += objetos
    return dy, dy + y0 - pdes.FOLGA_ABAIXO, objetos


def documento_cabos(res: ResultadoVPro, nome: str | None = None, nomes_apoios: list[str] | None = None,
                    ajustes: dict | None = None):
    """Documento do Estructo com a elevação e os cortes de cada cabo (um abaixo do outro), no padrão do FNSvigas e
    da viga protendida do modelo. Sobe ErroVPro quando o detalhe não cabe (placas…), com o motivo. `ajustes`: nome
    do cabo → ajustes do editor."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import documento as dd
    v = res.viga
    doc = dd.DocumentoDesenho(tipo="detalhe_tipico", nome=f"{nome or v.nome} - cabos", escala=vd.E)
    doc.niveis = []
    y_base = 0.0
    for c in v.cabos:
        dxf, _det, _d = _dxf_do_cabo(v, c, ajustes_do_cabo((ajustes or {}).get(c.nome)), _titulo_do_cabo(v, c),
                                     nomes_apoios)
        _dy, y_base, _obj = _empilhar(doc, dxf, 0.0, y_base)
    return doc


# --------------------------------------------------------------------------- passiva + cabos num detalhe só (VP.8)
# Pedido do Eng. Rodrigo (06/12/2026): «quero ver a armadura passiva junto com a elevação dos cabos; quero ver os botões
# de edição das elevações, de ajuste de traçado, como no FNSvigas». O documento é o da viga protendida do modelo
# (`protensao.desenho.documento`): a passiva das vigas de concreto armado e, abaixo, os cabos, alinhados em x (a face
# externa do 1º apoio no mesmo x), com `aplicacao["protensao"]` no formato que a aba «Protensão» do editor de
# armaduras lê. O cabo ATIVO é o editável (o editor de cabos do VigaCalc trata um cabo por detalhe); os outros vêm
# abaixo dele, só desenhados.
def documento_viga(res: ResultadoVPro, passiva: dict | None = None, ajustes: dict | None = None,
                   ativo: str | None = None, nome: str | None = None, edicoes: dict | None = None,
                   fretagem: bool = False):
    """Documento «armadura_viga» da calculadora: passiva (`detalhar_passiva`) + cabos, com as ferramentas da aba
    «Protensão». `ajustes`: nome do cabo → ajustes do editor; `ativo`: o cabo editável (padrão, o primeiro)."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.protensao import cabos as cb
    from estructo.protensao import desenho as pdes
    from estructo.protensao import editor as ped_estructo
    v = res.viga
    nome = nome or v.nome
    dim, arm = detalhar_passiva(res, **(passiva or {}), edicoes=edicoes)
    doc = vd.documento(dim, arm, nome)
    if not v.cabos:
        doc.aplicacao[pdes.CHAVE_APLICACAO] = {"erro": "a viga não tem cabos", "avisos": []}
        return doc
    c_ativo = next((c for c in v.cabos if c.nome == ativo), v.cabos[0])
    ordem = [c_ativo] + [c for c in v.cabos if c is not c_ativo]
    info = {"cordoalhas": int(c_ativo.n), "fck": v.fck, "ativa": c_ativo.protensao,
            "ok_servico": bool(res.ok_servico), "avisos": [], "cabo": c_ativo.nome,
            "cabos": [c.nome for c in v.cabos]}
    dx = v.s_inicio
    y_base, _ = pdes._limites_y(doc.objetos)
    y_base -= pdes.FOLGA_ABAIXO
    for k, c in enumerate(ordem):
        a = ajustes_do_cabo((ajustes or {}).get(c.nome))
        try:
            dxf, det, d = _dxf_do_cabo(v, c, a, _titulo_do_cabo(v, c), None)
        except ErroVPro as erro:
            if k == 0:
                info["erro"] = str(erro)
                doc.aplicacao[pdes.CHAVE_APLICACAO] = info
                return doc
            info["avisos"].append(str(erro))
            continue
        dy, y_base, objetos = _empilhar(doc, dxf, dx, y_base)
        if k:
            continue
        info.update({"objetos_cabos": [o.id for o in objetos], "origem_cabos": [dx, dy], "ajustes": a,
                     "eixos": [x for x, _ in cb.pdet.eixos_finais(det, cb.ped.para_ajustes(a))],
                     "objetos": ped_estructo.objetos_do_detalhe(det, a, getattr(dxf, "cortes_estructo", None)),
                     "ponta": d["nos"][0], "cabo_edicoes": []})
        try:                   # cordoalhas e ancoragens em 3D («Ferros em 3D» do editor), como no modelo (W.8)
            info["modelo_3d"] = cb.modelo_3d(det, a)
        except (ValueError, IndexError, KeyError) as erro:
            info["avisos"].append(f"3D dos cabos: {erro}")
        if fretagem and "modelo_3d" in info:
            # «Calcular e detalhar a fretagem» (Eng. Rodrigo, 06/12/2026): o mesmo cálculo e detalhe da viga
            # protendida do modelo (`protensao.desenho.fretagem_no_documento`, D-536), com σpi/fptk da calculadora
            pdes.fretagem_no_documento(doc, info, _vp_da_fretagem(res, dim, arm), dx, dy)
            y_base = min(y_base, pdes._limites_y(doc.objetos)[0] - pdes.FOLGA_ABAIXO)
    doc.aplicacao[pdes.CHAVE_APLICACAO] = info
    return doc


def _vp_da_fretagem(res: ResultadoVPro, dim, arm):
    """O que `protensao.desenho.fretagem_no_documento` lê da `VigaProcessada`: cobrimento e estribo da passiva, as
    barras (bitolas das faces) e σpi/fptk da protensão."""
    from types import SimpleNamespace
    frac = res.par.sigma_pi / res.par.fptk
    return SimpleNamespace(dimensionamento=dim, armacao=arm, protensao=SimpleNamespace(
        dimensionamento=SimpleNamespace(par=SimpleNamespace(frac_fptk=frac))))


def aplicar_acao(viga: VigaVPro, ajustes: dict, ativo: str, acao_: dict, r_min: float = R_MIN_PADRAO,
                 cobrimento: float = Z_MIN) -> tuple[list[Cabo], dict]:
    """A ação da aba «Protensão» (`protensao.editor.acao`) sobre a calculadora: (cabos, ajustes) novos. «Elevação do
    cabo» e «Trecho reto do cabo» mudam o traçado do cabo ativo pelos grips (valem no cálculo: a calculadora
    recalcula); o resto muda só o detalhe (ajustes do cabo ativo, como `protensao.editor.campos_da_acao`). Sobe
    ErroVPro se a ação não se aplica."""
    from estructo.protensao import cabos as cb
    from estructo.protensao import editor as ped_estructo
    cabos = list(viga.cabos)
    k = next((i for i, c in enumerate(cabos) if c.nome == ativo), None)
    if k is None:
        raise ErroVPro(f"Cabo {ativo} não existe.")
    ajustes = {n: copy.deepcopy(a) for n, a in (ajustes or {}).items()}
    tipo = acao_.get("tipo")
    if tipo == "cabo":
        e = acao_["edicao"]
        x0 = viga.eixos[0]
        if e[0] == "ponto":
            cabos[k] = elevar_ponto(cabos[k], viga, x0 + 100.0 * float(e[1]), float(e[2]), r_min, cobrimento)
        elif e[0] == "trecho":
            cabos[k] = trecho_reto(cabos[k], viga, x0 + 100.0 * float(e[1]), x0 + 100.0 * float(e[2]), float(e[3]),
                                   r_min, cobrimento)
        else:
            raise ErroVPro(f"Edição do cabo desconhecida: {e[0]}")
        return cabos, ajustes
    if tipo == "restaurar_detalhe":
        ajustes.pop(ativo, None)
        return cabos, ajustes
    a = ajustes_do_cabo(ajustes.get(ativo))
    _dxf, det, _d = _dxf_do_cabo(viga, cabos[k], a, "", None)
    if tipo == "secoes_eixos":
        novo = cb.gerar_secoes_nos_eixos(a, det)
    else:
        try:
            novo = cb.ped.aplicar(a, acao_, det, cb.ped.para_ajustes(a))
        except (ValueError, KeyError) as erro:
            raise ErroVPro(str(erro)) from erro
    ajustes[ativo] = ped_estructo._so_mudancas(novo)
    return cabos, ajustes


# ---------------------------------------------------------------------------------------------- ELS-W (wk)
# Decisão do Eng. Rodrigo (06/12/2026, cartão da thread): wk pela NBR 6118, 17.3.3.2, sem copiar o V-PRO (que dá wk
# na seção sem fissurar e sem passiva). Combinação frequente (11.8.3.2, ψ1), P∞ e o normal do pórtico do ELS como
# compressão no centroide; a seção só fissura se a tração no estádio I passar de α·fctk,inf (17.3.1 e 17.3.4: α = 1,5
# na retangular, 1,2/1,3 na T); fissurada, estádio II com αe = 15 (17.3.3.2), a ativa não aderente como força externa,
# a passiva da face tracionada = a maior entre a do ELU, a do ato e a mínima (`as_minima`).
WK_LIM = 0.2               # mm, Tabela 13.4: protensão parcial (nível 1), CAA I e II, combinação frequente
ALFA_E_II = 15.0           # 17.3.3.2
ETA1 = 2.25                # barras nervuradas (9.3.2.1)
PHI_PASSIVA = 10.0         # mm, bitola da passiva admitida no wk (hipótese, D-899)
ES = 210_000.0             # MPa


def sigma_s_estadio_ii(bw: float, h: float, d: float, as_: float, n: float, m: float,
                       alfa_e: float = ALFA_E_II) -> tuple[float, float]:
    """(x cm, σs MPa) da seção retangular bw × h (cm) fissurada, com a passiva as_ (cm²) a d (cm) da fibra comprimida,
    o normal n (kN, compressão +) no centroide e o momento m (kN·m, > 0, comprime a fibra de cima da conta). Concreto
    linear sem tração, aço αe·σc. Sem fissurar (x ≥ h) devolve σs = 0."""
    if as_ <= 0.0 or m <= 0.0:
        return h, 0.0
    mm = m * 100.0                                                    # kN·cm

    def residuo(x):
        # σc = 1: forças e momentos em torno do centroide por unidade de σc; N·(braço) = M·(força)
        c = 0.5 * bw * x
        t = alfa_e * as_ * (d - x) / x
        f = c - t
        mo = c * (h / 2.0 - x / 3.0) + t * (d - h / 2.0)
        return mm * f - n * mo

    lo, hi = 1e-6, min(d, h) - 1e-6
    if residuo(hi) < 0.0:            # nem com x = d a seção equilibra: comprimida inteira, sem tração na passiva
        return h, 0.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if residuo(mid) < 0.0 else (lo, mid)
    x = 0.5 * (lo + hi)
    c = 0.5 * bw * x
    t = alfa_e * as_ * (d - x) / x
    sigma_c = mm / (c * (h / 2.0 - x / 3.0) + t * (d - h / 2.0))      # kN/cm²
    return x, alfa_e * sigma_c * (d - x) / x * 10.0                   # MPa


def wk_nbr(sigma_s: float, phi: float, fctm_: float, rho_r: float, eta1: float = ETA1, es: float = ES) -> float:
    """wk (mm) de 17.3.3.2: o menor entre φ/(12,5·η1)·σs/Es·3σs/fctm e φ/(12,5·η1)·σs/Es·(4/ρr + 45)."""
    if sigma_s <= 0.0:
        return 0.0
    k = phi / (12.5 * eta1) * sigma_s / es
    return min(k * 3.0 * sigma_s / fctm_, k * (4.0 / rho_r + 45.0))


def els_w(res: ResultadoVPro, phi: float = PHI_PASSIVA) -> dict:
    """wk (mm) em cada x da grade, nas duas faces: {"inf", "sup", "sigma_s_inf", "sigma_s_sup", "fissurada_inf",
    "fissurada_sup", "lim"}."""
    v = res.viga
    sp = pc.SecaoProt(v.secao)
    bw, h = v.secao.bw, v.secao.h
    conc = fx.concreto(v.fck)
    d = h - res.par.dl
    li, ls, _lc, _ = pc._limites(replace(res.par, nivel=2), sp, v.fck, "freq")   # α·fctk,inf da ELS-F (17.3.4)
    e = res.esforcos
    mp = res.mpinf_iso + res.mpinf_hip
    n = res.pinf + e["n_els"]
    as_min = as_minima(res)
    # só no vão, entre os eixos dos apoios extremos (dentro do pilar não há flexão da viga; balanço livre entra)
    m_ = v.modelo
    x_ini = v.eixos[0] if m_.ext[0] != ef.LIVRE else 0.0
    x_fim = v.eixos[-1] if m_.ext[1] != ef.LIVRE else v.comprimento
    no_vao = (res.x >= x_ini - 1e-6) & (res.x <= x_fim + 1e-6)
    # 17.3.3.2: área de envolvimento da barra, 7,5φ em volta do seu centro (d′ da face), limitada à meia altura
    acr = bw * min(res.par.dl + 7.5 * phi / 10.0, h / 2.0)
    sai = {"lim": WK_LIM}
    for face, sinal, lim, as_elu, as_ato in (("inf", 1.0, li, res.as_inf, res.ato["As_inf"]),
                                             ("sup", -1.0, ls, res.as_sup, res.ato["As_sup"])):
        wk, ss, fiss = (np.zeros(len(res.x)) for _ in range(3))
        for caso in ("mqe_max", "mqe_min"):
            m = e["mg_els"] + res.par.psi1 * e[caso] + mp
            sig_i, sig_s = pc._tensoes(sp, n, m)
            sig = sig_i if face == "inf" else sig_s
            for i in range(len(res.x)):
                if not no_vao[i] or lim is None or sig[i] <= lim + 1e-9:
                    continue
                as_ = max(float(as_elu[i]), float(as_ato[i]), as_min)
                _x, s = sigma_s_estadio_ii(bw, h, d, as_, float(n[i]), sinal * float(m[i]))
                w = wk_nbr(s, phi, conc.fctm, as_ / acr)
                fiss[i] = 1.0
                if w > wk[i]:
                    wk[i], ss[i] = w, s
        sai[face], sai[f"sigma_s_{face}"], sai[f"fissurada_{face}"] = wk, ss, fiss.astype(bool)
    return sai
