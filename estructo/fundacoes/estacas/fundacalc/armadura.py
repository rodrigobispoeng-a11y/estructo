"""Armadura de estacas moldadas in loco: NBR 6122:2022 (Tabela 4) e NBR 6118:2026.

Unidades: dimensões da seção em cm, bitolas em mm, forças em kN, momentos em kN·m, tensões em
MPa. Cargas no topo da estaca (valores característicos), eixos globais: Fz ao longo da estaca
(positiva = compressão, negativa = tração), Fx e Fy horizontais, Mx e My momentos.

A seção de verificação é a do topo, com Nd = γf·Fz, Md = γf·√(Mx² + My²) e
Vd = γf·√(Fx² + Fy²): flexo-compressão ou flexo-tração oblíqua pelo diagrama de interação da
seção circular (domínios da NBR 6118, 17.2) e cisalhamento pelo modelo I (NBR 6118, 17.4.2.2),
com o M0 do Vc calculado com γf = 1,0 e o maior Md ao longo da estaca.
"""

import math
from dataclasses import dataclass, field, replace

from estructo.concreto import ancoragem as anc

from . import calculo as calc
from . import parametros as pm

KG_POR_M_MM2 = 7850 * math.pi / 4 * 1e-6  # massa linear do aço: 0,006165·φ² kg/m (φ em mm)
ES_KPA = 210e6                             # NBR 6118, 8.3.5: Es = 210 GPa
EPS_CU, EPS_C2, EPS_SU = 3.5e-3, 2.0e-3, 10e-3  # concretos até C50 (NBR 6118, 8.2.10.1)

# Estribo (φt em mm, espaçamento em cm) em função da bitola longitudinal φl (mm). São as bitolas
# longitudinais disponíveis; as verificações da NBR 6118 (φt ≥ φl/4, s máximo) continuam valendo.
ESTRIBOS = {10.0: (5.0, 12.0), 12.5: (6.3, 15.0), 16.0: (6.3, 18.0), 20.0: (6.3, 20.0),
            25.0: (8.0, 20.0)}
BITOLAS_LONGITUDINAIS = list(ESTRIBOS)
BITOLAS_ESTRIBO = [5.0, 6.3, 8.0, 10.0, 12.5]
COBRIMENTO_PADRAO_CM = 4.5


def limites_estribo(r: "ResultadoArmadura", phi_l_mm: float,
                    phi_t_mm: float) -> tuple[float, float]:
    """(φt mínimo em mm, s máximo em cm) do estribo editado à mão: o maior φt e o menor s entre
    a tabela da bitola longitudinal, a NBR 6118 (18.4.3: φt ≥ 5 mm e φl/4; s ≤ 20 cm, D e
    12·φl) e o cisalhamento calculado (Vsw ≥ Vd − Vc nas seções armadas, com o φt dado)."""
    t_tab, s_tab = ESTRIBOS[phi_l_mm]
    s_lim = min(s_tab, r.s_max or s_tab)
    asw = 2 * math.pi * phi_t_mm ** 2 / 4e6
    for l in r.secoes:
        if l["barras"] and l["vd"] > l["vc"] and r.fywd > 0:
            s_lim = min(s_lim, asw * 0.9 * r.d_util * r.fywd * 1000 / (l["vd"] - l["vc"]) * 100)
    return max(t_tab, r.phi_t_min), s_lim


def bitola_disponivel(phi_l_mm: float) -> float:
    """A bitola longitudinal da tabela mais próxima (projetos antigos com 6,3, 8 ou 32 mm)."""
    return min(BITOLAS_LONGITUDINAIS, key=lambda b: (abs(b - phi_l_mm), b))


@dataclass
class Armadura:
    n_barras: int = 6
    phi_l_mm: float = 10.0
    phi_t_mm: float = 5.0
    s_cm: float = 12.0
    cobrimento_cm: float = COBRIMENTO_PADRAO_CM
    dmax_mm: float = 19.0
    comprimento_m: float | None = None  # None: usa o comprimento mínimo
    barras_min: int = 6                 # NBR 6118, 18.4.2.1; menos, só por critério do projeto (D-2798)
    n_topo: int = 0                     # Estructo (SE.6d): estribos mais próximos no topo do tubulão (fretagem); 0: um espaçamento só
    s_topo_cm: float = 0.0              # o espaçamento deles

    @property
    def as_cm2(self) -> float:
        return self.n_barras * math.pi * self.phi_l_mm ** 2 / 400


@dataclass
class Cargas:
    """Cargas características no topo da estaca (kN e kN·m). fz = None: usa Padm."""
    fz: float | None = None
    fx: float = 0.0
    fy: float = 0.0
    mx: float = 0.0
    my: float = 0.0


@dataclass
class Verificacao:
    item: str
    calculado: str
    limite: str
    ok: bool
    referencia: str


@dataclass
class ResultadoArmadura:
    aplicavel: bool
    motivo: str = ""
    armadura: Armadura = field(default_factory=Armadura)
    cargas: Cargas = field(default_factory=Cargas)
    fz: float = 0.0              # kN característica usada (Padm quando não informada)
    fz_informada: bool = False
    tracao: bool = False
    gama_f: float = 1.4
    ac_cm2: float = 0.0
    as_cm2: float = 0.0
    taxa: float = 0.0            # %
    taxa_min: float = 0.0        # % (NBR 6122)
    as_min_6122: float = 0.0     # cm²
    fyd: float = 0.0             # MPa
    fcd: float = 0.0             # MPa
    nd: float = 0.0              # kN (compressão +)
    md: float = 0.0              # kN·m
    vd: float = 0.0              # kN
    as_min_6118: float = 0.0     # cm²
    as_max_6118: float = 0.0     # cm²
    nrd_max: float = 0.0         # kN
    nrd_min: float = 0.0         # kN (tração, negativo)
    mrd: float = 0.0             # kN·m, para Nd
    diagrama: list[tuple[float, float]] = field(default_factory=list)  # (N, MRd)
    bw: float = 0.0              # m
    d_util: float = 0.0          # m
    vrd2: float = 0.0            # kN
    vc: float = 0.0              # kN
    vsw: float = 0.0             # kN
    fywd: float = 0.0            # MPa
    comp_min: float = 0.0        # m
    comp_motivo: str = ""
    comp_adotado: float = 0.0    # m
    phi_t_min: float = 0.0       # mm
    s_max: float = 0.0           # cm
    d_barras_cm: float = 0.0     # diâmetro do círculo dos eixos das barras
    espac_eixo_mm: float = 0.0
    espac_livre_mm: float = 0.0
    livre_min_mm: float = 0.0
    eixo_max_mm: float = 0.0
    n_estribos: int = 0
    comp_estribo_m: float = 0.0
    peso_long_kg: float = 0.0
    peso_estr_kg: float = 0.0
    verificacoes: list[Verificacao] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    winkler: bool = False        # esforços ao longo da estaca (Winkler) ou só no topo
    fck: float = 0.0             # MPa de projeto
    sigma_t_adm: float = 0.0     # MPa: tração admissível sem armadura
    nd_max: float = 0.0          # kN: maior Nd (armadura mínima)
    z_critico: float = 0.0       # m: seção crítica à flexão (maior Md/MRd)
    critica_com_barras: bool = True
    # seção de momento máximo (pode não ser a crítica: abaixo da armadura o MRd é menor)
    z_mmax: float = 0.0
    nd_mmax: float = 0.0
    md_mmax: float = 0.0
    mrd_mmax: float = 0.0
    mmax_com_barras: bool = True
    z_critico_v: float = 0.0     # m: seção crítica ao cisalhamento
    critica_v_com_barras: bool = True  # False: concreto simples (NBR 6118, 24.5.2.3)
    secoes: list[dict] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.aplicavel and all(v.ok for v in self.verificacoes)

    @property
    def as_necessaria(self) -> float:
        return max(self.as_min_6122, self.as_min_6118)

    @property
    def vrd3(self) -> float:
        return self.vc + self.vsw

    @property
    def uso_flexao(self) -> float:
        """Maior Md/MRd entre as seções (∞ quando Nd está fora dos limites da seção)."""
        return max((l["uso_f"] for l in self.secoes), default=0.0)

    @property
    def uso_cisalhamento(self) -> float:
        return max((l["uso_v"] for l in self.secoes), default=0.0)


def _n(v: float, casas: int = 2) -> str:
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- flexão composta (seção circular)


@dataclass(eq=False)
class _Secao:
    r: float                           # m
    barras: list[tuple[float, float]]  # coordenadas (m) em relação ao centro
    a_barra: float                     # m²
    sig_c: float                       # kPa: 0,85·fcd
    fyd: float                         # kPa
    # item 11 do 3º ranking de desempenho (13/12/2026): o que não muda entre as chamadas de `_esforcos` da mesma seção
    # (as faixas do círculo, as barras projetadas por ângulo e os (N, M) já calculados), guardado na própria seção
    _faixas: dict = field(default_factory=dict, repr=False)
    _por_angulo: dict = field(default_factory=dict, repr=False)
    _memo: dict = field(default_factory=dict, repr=False)


def _secao(d_m: float, a: Armadura, sig_c: float, fyd: float) -> _Secao:
    r_b = (d_m - 2 * a.cobrimento_cm / 100 - 2 * a.phi_t_mm / 1000 - a.phi_l_mm / 1000) / 2
    barras = [(r_b * math.cos(2 * math.pi * i / a.n_barras),
               r_b * math.sin(2 * math.pi * i / a.n_barras)) for i in range(a.n_barras)]
    return _Secao(d_m / 2, barras, math.pi * a.phi_l_mm ** 2 / 4e6, sig_c, fyd)


def _faixas_da_secao(sec: _Secao, faixas: int) -> tuple:
    """(dy, [(y, 2·largura/2, braço r − y)]) das faixas horizontais do círculo, de cima para baixo."""
    guardadas = sec._faixas.get(faixas)
    if guardadas is None:
        h, r = 2 * sec.r, sec.r
        dy = h / faixas
        lista = []
        for k in range(faixas):
            y = (k + 0.5) * dy
            lista.append((y, 2 * math.sqrt(max(r * r - (y - r) ** 2, 0.0)), r - y))
        guardadas = sec._faixas[faixas] = (dy, lista)
    return guardadas


def _barras_no_angulo(sec: _Secao, ang: float) -> tuple:
    """(ys, d, x23): a profundidade de cada barra a partir da fibra mais comprimida, a altura útil e a linha neutra
    da fronteira dos domínios 2 e 3, com o lado comprimido na direção `ang`."""
    guardadas = sec._por_angulo.get(ang)
    if guardadas is None:
        h, r = 2 * sec.r, sec.r
        ys = [r - (bx * math.cos(ang) + by * math.sin(ang)) for bx, by in sec.barras]
        d = max(ys) if ys else h
        guardadas = sec._por_angulo[ang] = (ys, d, EPS_CU / (EPS_CU + EPS_SU) * d)
    return guardadas


def _esforcos(sec: _Secao, x: float, ang: float, faixas: int = 60) -> tuple[float, float]:
    """(N, M) resistentes para a linha neutra a x (m) da fibra mais comprimida, com o lado
    comprimido na direção `ang`. Domínios da NBR 6118: pivôs εs = 10 ‰, εc = 3,5 ‰ e 2 ‰ a 3h/7.

    Item 11 do 3º ranking de desempenho (13/12/2026): as mesmas contas, na mesma ordem, de antes (o resultado é o
    mesmo, bit a bit); as faixas e as barras projetadas saem da seção guardada, a soma das faixas para na primeira
    faixa tracionada (abaixo dela, εc ≤ 0 em todas: φ > 0 e y cresce) e o mesmo (x, ângulo) volta da memória (a
    bisseção do `_mrd` começa sempre no mesmo intervalo, e os primeiros passos se repetem entre as seções)."""
    chave = (x, ang, faixas)
    guardado = sec._memo.get(chave)
    if guardado is not None:
        return guardado
    h, r = 2 * sec.r, sec.r
    ys, d, x23 = _barras_no_angulo(sec, ang)
    if x < x23:
        phi = EPS_SU / (d - x)
    elif x <= h:
        phi = EPS_CU / x
    else:
        phi = EPS_C2 / (x - (1 - EPS_C2 / EPS_CU) * h)
    n = m = 0.0
    dy, lista = _faixas_da_secao(sec, faixas)
    sig_c = sec.sig_c
    for y, largura, braco in lista:
        e = phi * (x - y)
        if not e > 0:
            break
        s = sig_c * (1 - (1 - min(e, EPS_C2) / EPS_C2) ** 2)
        f = s * largura * dy
        n += f
        m += f * braco
    fyd, a_barra = sec.fyd, sec.a_barra
    for y in ys:
        f = max(-fyd, min(fyd, ES_KPA * phi * (x - y))) * a_barra
        n += f
        m += f * (r - y)
    guardado = sec._memo[chave] = (n, m)
    return guardado


def _dentro(sec: _Secao, nd: float) -> bool:
    lo, hi = _limites(sec)
    return lo - 1e-9 <= nd <= hi + 1e-9


def _limites(sec: _Secao) -> tuple[float, float]:
    h = 2 * sec.r
    return _esforcos(sec, -1e4 * h, 0.0)[0], _esforcos(sec, 1e4 * h, 0.0)[0]


def _mrd(sec: _Secao, nd: float, ang: float) -> float:
    h = 2 * sec.r
    lo, hi = -1e4 * h, 1e4 * h
    n_lo, n_hi = _esforcos(sec, lo, ang)[0], _esforcos(sec, hi, ang)[0]
    if not n_lo <= nd <= n_hi:
        return 0.0
    for _ in range(60):
        meio = (lo + hi) / 2
        if _esforcos(sec, meio, ang)[0] < nd:
            lo = meio
        else:
            hi = meio
    return abs(_esforcos(sec, (lo + hi) / 2, ang)[1])


def _pior_angulo(sec: _Secao, nd: float, n_barras: int) -> tuple[float, float]:
    """Menor MRd entre as orientações do momento em relação às barras (0 a π/n)."""
    angulos = [math.pi / max(n_barras, 1) * k / 3 for k in range(4)]
    return min(((_mrd(sec, nd, a), a) for a in angulos), key=lambda t: t[0])


# ---------------------------------------------------------------- verificação


def comprimento_minimo(res: calc.Resultado, par: pm.Parametros, tracao: bool,
                       s_tensao: float | None = None) -> tuple[float, str]:
    """Comprimento mínimo da armadura longitudinal a partir do topo da estaca (m)."""
    tipo = par.tipos[res.estaca.tipo]
    L = res.geometria.comprimento
    if tipo["arm_integral"]:
        return L, "armadura em todo o comprimento (NBR 6122, Tabela 4)"
    if tracao:
        return L, "estaca tracionada: armadura em todo o comprimento"
    if res.estrutural.precisa_armar:
        return L, (f"tensão média {_n(res.estrutural.sigma)} MPa acima de "
                   f"{_n(res.estrutural.sigma_lim, 1)} MPa: armar em todo o comprimento "
                   "(NBR 6122, Tabela 4)")
    tabela = min(tipo["comp_arm_min"], L)
    if s_tensao is not None and s_tensao > tabela + 1e-9:
        return min(s_tensao, L), ("até a seção em que as tensões dos esforços de Winkler ficam "
                                  "dentro das admissíveis para concreto simples")
    return tabela, ("comprimento útil mínimo, com o trecho de ligação com o bloco (NBR 6122, "
                    "Tabela 4)")


def vrd_concreto_simples(nd: float, ac: float, fck: float, gama_c: float) -> float:
    """Força cortante resistente (kN) da seção circular de concreto simples, abaixo da armadura.

    NBR 6118:2023, 24.5.2.1: γc = 1,2·1,4 = 1,68 no concreto simples (aqui o maior entre esse e o
    γc da NBR 6122, Tabela 4); fctd = fctk,inf/γc. 24.5.2.3: τwRd = 0,30·fctd na flexão simples e
    na flexo-tração e τwRd = 0,30·fctd·(1 + 3·σcmd/fck), com (1 + 3·σcmd/fck) ≤ 2, na
    flexo-compressão (σcmd = Nd/A). τwd = (4/3)·Vd/A: máximo elástico da seção circular (hipótese;
    a NBR 6118 não dá a expressão de τwd), logo VRd = τwRd·(3/4)·A."""
    gc = max(gama_c, 1.2 * 1.4)
    fctd = anc.fctd(fck, gc)
    fator = min(1 + 3 * max(nd, 0.0) / ac / 1000 / fck, 2.0)
    return 0.30 * fctd * fator * 1000 * ac * 3 / 4


def comprimento_por_tensoes(res: calc.Resultado, wk, par: pm.Parametros,
                            gama_f: float) -> tuple[float | None, float]:
    """Distância ao topo até onde a seção sem armadura não atende às tensões admissíveis com os
    esforços característicos de Winkler: σmáx = N/A + M/W ≤ σ da Tabela 4 e
    σmín = N/A − M/W ≥ −fctk,inf/(γc·γf) e γf·V ≤ VRd do concreto simples
    (`vrd_concreto_simples`, NBR 6118, 24.5.2.3). Retorna (s necessária ou None, σt,adm em MPa)."""
    tipo = par.tipos[res.estaca.tipo]
    geo = res.geometria
    fck = res.estrutural.fck
    sig_t = anc.fctd(fck, res.estrutural.gama_c * gama_f)
    w_mod = math.pi * geo.d ** 3 / 32 if geo.forma == "circular" else geo.d ** 3 / 6
    falhas = []
    for i, no in enumerate(wk.nos):
        s_med = no.n / geo.ac / 1000
        s_flex = no.m / w_mod / 1000
        excede_c = tipo["sigma_lim"] > 0 and s_med + s_flex > tipo["sigma_lim"] + 1e-9
        # cisalhamento do concreto simples (NBR 6118, 24.5.2.3), com os esforços de cálculo
        excede_v = gama_f * no.v > vrd_concreto_simples(gama_f * no.n, geo.ac, fck,
                                                         res.estrutural.gama_c) + 1e-9
        if excede_c or excede_v or s_med - s_flex < -sig_t - 1e-9:
            falhas.append(i)
    if not falhas:
        return None, sig_t
    i = min(max(falhas) + 1, len(wk.nos) - 1)
    return wk.nos[i].s, sig_t


def _secao_cisalhamento(nd: float, md: float, d_m: float, bw: float, d_util: float, fck: float,
                        gama_c: float, gama_f: float, msd_max: float) -> tuple[float, float]:
    """(Vc, VRd2) do modelo I (NBR 6118:2026, 17.4.2.2), com bw = D e d = 0,8·D na seção
    circular (ACI 318-19, 22.5.2.2; a NBR 6118 não define bw e d do círculo).

    VRd2 = 0,27·(1 − fck/250)·fcd·bw·d; Vc0 = 0,6·fctd·bw·d, fctd = 0,7·0,3·fck^(2/3)/γc (8.2.5).
    Flexo-compressão (17.4.2.2 c): Vc = Vc0·(1 + M0/MSd,máx) ≤ 2·Vc0, com M0 o momento que anula
    a compressão na borda tracionada, calculado com γf = 1,0 (Nk = Nd/γf): M0 = Nk·W/A = Nk·D/8
    no círculo; MSd,máx é o maior momento de cálculo no trecho (`msd_max`).
    Flexo-tração: Vc = Vc0 com a linha neutra cortando a seção (Md da própria seção), 0 fora."""
    fctd = anc.fctd(fck, gama_c)
    vc0 = 0.6 * fctd * 1000 * bw * d_util
    vrd2 = 0.27 * (1 - fck / 250) * fck / gama_c * 1000 * bw * d_util
    if nd >= 0:
        m0 = nd / gama_f * d_m / 8  # γf = 1,0 no M0 (17.4.2.2 c)
        vc = 2 * vc0 if msd_max <= 0 else min(vc0 * (1 + m0 / msd_max), 2 * vc0)
    else:  # flexo-tração: Vc0 com a linha neutra cortando a seção, 0 fora dela
        vc = vc0 if md > abs(nd) * d_m / 8 else 0.0
    return vc, vrd2


def verificar(res: calc.Resultado, a: Armadura, par: pm.Parametros,
              cargas: Cargas | None = None, wk=None) -> ResultadoArmadura:
    """Verifica a armadura. Com `wk` (analise.ResultadoWinkler), em todas as seções ao longo da
    estaca; sem ele, só na seção do topo."""
    e, geo = res.estaca, res.geometria
    cargas = cargas or Cargas()
    if e.tipo in pm.PRE_MOLDADAS:
        return ResultadoArmadura(False, "Pré-moldadas: armadura definida no projeto do fabricante "
                                        "(NBR 6118 e NBR 9062).", a, cargas)
    tipo = par.tipos[e.tipo]
    r = ResultadoArmadura(True, armadura=a, cargas=cargas)
    d_cm = geo.d * 100
    r.ac_cm2 = geo.ac * 1e4
    r.as_cm2 = a.as_cm2
    r.taxa = r.as_cm2 / r.ac_cm2 * 100
    r.gama_f = gf = tipo["gama_f"]
    r.winkler = wk is not None

    r.fz_informada = cargas.fz is not None
    r.fz = cargas.fz if cargas.fz is not None else res.padm_final
    r.tracao = r.fz < 0

    # materiais (fck de projeto: NBR 6122, Tabela 4)
    fck = res.estrutural.fck
    r.fck = fck
    r.fyd = tipo["fyk"] / tipo["gama_s"]
    r.fcd = fck / res.estrutural.gama_c
    sig_c = par.coef_rusch * r.fcd * 1000
    sec = _secao(geo.d, a, sig_c, r.fyd * 1000)
    sec0 = _Secao(geo.d / 2, [], 0.0, sig_c, r.fyd * 1000)  # trecho sem armadura
    r.nrd_min, r.nrd_max = _limites(sec)

    # comprimento da armadura
    s_tensao = None
    if wk is not None:
        s_tensao, r.sigma_t_adm = comprimento_por_tensoes(res, wk, par, gf)
    r.comp_min, r.comp_motivo = comprimento_minimo(res, par, r.tracao, s_tensao)
    r.comp_adotado = a.comprimento_m if a.comprimento_m else r.comp_min

    # seções verificadas: (distância ao topo, profundidade, N, M, V) característicos
    if wk is not None:
        secoes = [(no.s, no.z, no.n, no.m, no.v) for no in wk.nos]
    else:
        secoes = [(0.0, e.topo, r.fz, math.hypot(cargas.mx, cargas.my),
                   math.hypot(cargas.fx, cargas.fy))]
        if cargas.fx or cargas.fy or cargas.mx or cargas.my:
            r.avisos.append("Verificação só na seção do topo: os momentos informados devem ser "
                            "os máximos ao longo da estaca.")

    r.bw, r.d_util = geo.d, 0.8 * geo.d  # seção circular: bw = D e d = 0,8·D
    asw = 2 * math.pi * a.phi_t_mm ** 2 / 4e6  # estribo circular: dois ramos
    fywd = r.fywd = min(tipo["fyk"] / tipo["gama_s"], 435.0)
    vsw = asw / (a.s_cm / 100) * 0.9 * r.d_util * fywd * 1000 if a.s_cm > 0 else 0.0

    # MSd,máx do Vc (NBR 6118, 17.4.2.2 c): o maior Md ao longo da estaca, a favor da segurança
    msd_max = gf * max(m for _, _, _, m, _ in secoes)
    pior_f = pior_v = None
    for s, z, n, m, v in secoes:
        barras = s <= r.comp_adotado + 1e-9
        nd, md, vd = gf * n, gf * m, gf * v
        if barras:
            mrd, ang = _pior_angulo(sec, nd, a.n_barras)
        else:
            mrd, ang = _mrd(sec0, nd, 0.0), 0.0
        uso_f = (md / mrd if mrd > 0 else (0.0 if md <= 0 and mrd == 0 and
                                           _dentro(sec if barras else sec0, nd) else math.inf))
        vc, vrd2 = _secao_cisalhamento(nd, md, geo.d, r.bw, r.d_util, fck, res.estrutural.gama_c,
                                       gf, msd_max)
        if not barras:
            # concreto simples abaixo da armadura (NBR 6118, 24.5.2.3)
            vc = vrd_concreto_simples(nd, geo.ac, fck, res.estrutural.gama_c)
        vsw_i = vsw if barras else 0.0
        uso_v = vd / min(vrd2, vc + vsw_i) if min(vrd2, vc + vsw_i) > 0 else \
            (0.0 if vd <= 0 else math.inf)
        linha = {"s": s, "z": z, "nd": nd, "md": md, "vd": vd, "mrd": mrd, "vc": vc,
                 "vsw": vsw_i, "vrd2": vrd2, "uso_f": uso_f, "uso_v": uso_v, "barras": barras,
                 "ang": ang}
        r.secoes.append(linha)
        if pior_f is None or uso_f > pior_f["uso_f"] + 1e-12:
            pior_f = linha
        if pior_v is None or uso_v > pior_v["uso_v"] + 1e-12:
            pior_v = linha

    r.z_critico, r.critica_com_barras = pior_f["z"], pior_f["barras"]
    r.nd, r.md, r.mrd = pior_f["nd"], pior_f["md"], pior_f["mrd"]
    mmax = max(r.secoes, key=lambda l: l["md"])
    r.z_mmax, r.nd_mmax, r.md_mmax = mmax["z"], mmax["nd"], mmax["md"]
    r.mrd_mmax, r.mmax_com_barras = mmax["mrd"], mmax["barras"]
    r.z_critico_v = pior_v["z"]
    r.vd, r.vc, r.vsw, r.vrd2 = pior_v["vd"], pior_v["vc"], pior_v["vsw"], pior_v["vrd2"]
    r.critica_v_com_barras = pior_v["barras"]
    sec_crit = sec if pior_f["barras"] else sec0
    lim = _limites(sec_crit)
    if lim[1] > lim[0]:
        passos = 30
        r.diagrama = [(nn, _mrd(sec_crit, nn, pior_f["ang"])) for nn in
                      (lim[0] + (lim[1] - lim[0]) * k / passos for k in range(passos + 1))]

    # taxas mínima e máxima (NBR 6122, Tabela 4 e NBR 6118, 17.3.5.3), com o maior Nd
    nd_max = max(max(l["nd"] for l in r.secoes), 0.0)
    r.nd_max = nd_max
    r.taxa_min = tipo["taxa_arm_min"]
    r.as_min_6122 = r.taxa_min / 100 * r.ac_cm2
    r.as_min_6118 = max(0.15 * nd_max / (r.fyd / 10), 0.004 * r.ac_cm2)
    r.as_max_6118 = 0.04 * r.ac_cm2

    # detalhamento (NBR 6118, 18.4)
    r.phi_t_min = max(5.0, a.phi_l_mm / 4)
    r.s_max = min(20.0, d_cm, 12 * a.phi_l_mm / 10)
    r.d_barras_cm = d_cm - 2 * a.cobrimento_cm - 2 * a.phi_t_mm / 10 - a.phi_l_mm / 10
    n = max(a.n_barras, 1)
    r.espac_eixo_mm = r.d_barras_cm * 10 * math.sin(math.pi / n) if n > 1 else 0.0
    r.espac_livre_mm = r.espac_eixo_mm - a.phi_l_mm
    r.livre_min_mm = max(20.0, a.phi_l_mm, 1.2 * a.dmax_mm)
    r.eixo_max_mm = min(2 * d_cm * 10, 400.0)

    # quantitativo (sem ganchos nem traspasses)
    r.n_estribos = int(r.comp_adotado * 100 // a.s_cm) + 1 if a.s_cm > 0 else 0
    if a.n_topo:
        r.n_estribos = a.n_topo + int((r.comp_adotado * 100 - a.cobrimento_cm - a.phi_t_mm / 10 - (a.n_topo - 1) * a.s_topo_cm) // a.s_cm)
    d_estribo = d_cm - 2 * a.cobrimento_cm - a.phi_t_mm / 10
    r.comp_estribo_m = math.pi * d_estribo / 100
    r.peso_long_kg = a.n_barras * r.comp_adotado * KG_POR_M_MM2 * a.phi_l_mm ** 2
    r.peso_estr_kg = r.n_estribos * r.comp_estribo_m * KG_POR_M_MM2 * a.phi_t_mm ** 2

    v = r.verificacoes
    padm_t = res.tracao.padm
    k = par.kn_por_tf

    def t(x: float) -> str:
        return f"{_n(x / k)} tf"

    def tm(x: float) -> str:
        return f"{_n(x / k)} tf·m"

    if r.tracao:
        v.append(Verificacao("Tração geotécnica: |Fz| ≤ Padm,t", t(-r.fz), f"≤ {t(padm_t)}", -r.fz <= padm_t + 1e-9, "NBR 6122"))
    else:
        v.append(Verificacao("Compressão: Fz ≤ Padm", t(r.fz), f"≤ {t(res.padm_final)}", r.fz <= res.padm_final + 1e-9,
                             "NBR 6122"))
    def secao_txt(com_barras: bool) -> str:
        return "seção armada" if com_barras else "concreto simples, abaixo da armadura"

    esforco = "Flexo-" + ("tração" if r.tracao else "compressão") + " oblíqua"
    v.append(Verificacao(esforco,
                         f"z = {_n(r.z_critico)} m (maior Md/MRd; {secao_txt(r.critica_com_barras)})"
                         f": Nd = {t(r.nd)}; Md = {tm(r.md)}",
                         f"Md ≤ MRd = {tm(r.mrd)}", r.uso_flexao <= 1 + 1e-9,
                         "NBR 6118, 17.2"))
    if r.winkler and abs(r.z_mmax - r.z_critico) > 1e-9:
        v.append(Verificacao(esforco + " — momento máximo",
                             f"z = {_n(r.z_mmax)} m ({secao_txt(r.mmax_com_barras)}): "
                             f"Nd = {t(r.nd_mmax)}; Md = {tm(r.md_mmax)}",
                             f"Md ≤ MRd = {tm(r.mrd_mmax)}",
                             r.md_mmax <= r.mrd_mmax + 1e-9, "NBR 6118, 17.2"))
    v.append(Verificacao("Cisalhamento: compressão diagonal",
                         f"z = {_n(r.z_critico_v)} m: Vd = {t(r.vd)}",
                         f"≤ VRd2 = {t(r.vrd2)}", r.vd <= r.vrd2 + 1e-9,
                         "NBR 6118, 17.4.2.2"))
    if r.critica_v_com_barras:
        v.append(Verificacao("Cisalhamento: tração diagonal",
                             f"z = {_n(r.z_critico_v)} m: Vd = {t(r.vd)}",
                             f"≤ VRd3 = Vc + Vsw = {_n(r.vc / k)} + {t(r.vsw)}",
                             r.vd <= r.vrd3 + 1e-9, "NBR 6118, 17.4.2.2"))
    else:
        v.append(Verificacao("Cisalhamento: tração diagonal",
                             f"z = {_n(r.z_critico_v)} m (concreto simples, abaixo da armadura): "
                             f"Vd = {t(r.vd)}",
                             f"≤ VRd = 0,30·fctd·(1 + 3·σcmd/fck)·(3/4)·A = {t(r.vc)}",
                             r.vd <= r.vc + 1e-9, "NBR 6118, 24.5.2.3 (concreto simples)"))
    v.append(Verificacao("Taxa mínima de armadura", f"{_n(r.taxa, 3)} % ({_n(r.as_cm2)} cm²)",
                         f"≥ {_n(r.taxa_min, 2)} % ({_n(r.as_min_6122)} cm²)",
                         r.as_cm2 >= r.as_min_6122 - 1e-9, "NBR 6122, Tabela 4"))
    v.append(Verificacao("Armadura mínima (0,15·Nd/fyd ≥ 0,4 % Ac)", f"{_n(r.as_cm2)} cm²",
                         f"≥ {_n(r.as_min_6118)} cm²", r.as_cm2 >= r.as_min_6118 - 1e-9,
                         "NBR 6118, 17.3.5.3.1"))
    v.append(Verificacao("Armadura máxima", f"{_n(r.as_cm2)} cm²",
                         f"≤ {_n(r.as_max_6118)} cm² (4 % Ac)", r.as_cm2 <= r.as_max_6118 + 1e-9,
                         "NBR 6118, 17.3.5.3.2"))
    v.append(Verificacao("Comprimento da armadura longitudinal", f"{_n(r.comp_adotado)} m",
                         f"≥ {_n(r.comp_min)} m", r.comp_adotado >= r.comp_min - 1e-9,
                         "NBR 6122, Tabela 4"))
    v.append(Verificacao("Número de barras", f"{a.n_barras}", f"≥ {a.barras_min}",
                         a.n_barras >= a.barras_min, "NBR 6118, 18.4.2.1" if a.barras_min >= 6 else "critério do projeto"))
    v.append(Verificacao("Diâmetro das barras longitudinais", f"{_n(a.phi_l_mm, 1)} mm",
                         f"10 mm ≤ φl ≤ {_n(d_cm * 10 / 8, 1)} mm (b/8)",
                         10.0 <= a.phi_l_mm <= d_cm * 10 / 8, "NBR 6118, 18.4.2.1"))
    v.append(Verificacao("Espaçamento livre entre barras", f"{_n(r.espac_livre_mm, 0)} mm",
                         f"≥ {_n(r.livre_min_mm, 0)} mm (20 mm; φl; 1,2·dmáx)",
                         r.espac_livre_mm >= r.livre_min_mm - 1e-9, "NBR 6118, 18.4.2.2"))
    v.append(Verificacao("Espaçamento entre eixos das barras", f"{_n(r.espac_eixo_mm, 0)} mm",
                         f"≤ {_n(r.eixo_max_mm, 0)} mm (2b; 400 mm)",
                         r.espac_eixo_mm <= r.eixo_max_mm + 1e-9, "NBR 6118, 18.4.2.2"))
    v.append(Verificacao("Diâmetro do estribo", f"{_n(a.phi_t_mm, 1)} mm",
                         f"≥ {_n(r.phi_t_min, 1)} mm (5 mm; φl/4)",
                         a.phi_t_mm >= r.phi_t_min - 1e-9, "NBR 6118, 18.4.3"))
    v.append(Verificacao("Espaçamento dos estribos", f"{_n(a.s_cm, 1)} cm",
                         f"≤ {_n(r.s_max, 1)} cm (20 cm; b; 12·φl)",
                         0 < a.s_cm <= r.s_max + 1e-9, "NBR 6118, 18.4.3"))
    return r


# verificações que a troca de barras não muda: a busca da armadura mínima não as considera
_FORA_DO_ARRANJO = ("Compressão: Fz", "Tração geotécnica", "Cisalhamento: compressão diagonal",
                    "Comprimento da armadura")
# as que mais barras podem deixar de atender (cabem na seção?) ficam fora do critério de
# resistência da busca binária e são conferidas no fim
_DE_DETALHAMENTO = ("Armadura máxima", "Espaçamento livre", "Diâmetro das barras")
N_BARRAS_MAX = 40


def armadura_minima(res: calc.Resultado, base: Armadura, par: pm.Parametros,
                    cargas: Cargas | None = None, wk=None, bitolas=None) -> Armadura | None:
    """O arranjo com menos barras (a partir de `base.barras_min`) que atende às verificações que dependem das
    barras e, com esse número, a menor bitola, até a armadura máxima de 4 % Ac; prefere-se
    6 φ 20 a 17 φ 10, mais trabalhoso de montar. Cobrimento, agregado e comprimento vêm de
    `base`. None: nenhum arranjo atende.

    Com o número de barras fixo, a resistência e as taxas crescem com a bitola: busca binária
    nas bitolas e, depois, a primeira dali em diante que também cabe na seção."""
    if res.estaca.tipo in pm.PRE_MOLDADAS:
        return None
    ac = res.geometria.ac * 1e4
    feitas: dict[tuple[int, float], list[Verificacao]] = {}

    def itens(a: Armadura) -> list[Verificacao]:
        chave = (a.n_barras, a.phi_l_mm)
        if chave not in feitas:
            feitas[chave] = [v for v in verificar(res, a, par, cargas, wk).verificacoes
                             if not v.item.startswith(_FORA_DO_ARRANJO)]
        return feitas[chave]

    def resiste(a: Armadura) -> bool:
        return all(v.ok for v in itens(a) if not v.item.startswith(_DE_DETALHAMENTO))

    for n in range(base.barras_min, N_BARRAS_MAX + 1):
        candidatos = []
        for phi in sorted(bitolas if bitolas is not None else BITOLAS_LONGITUDINAIS):
            phi_t, s = ESTRIBOS[phi]
            a = replace(base, n_barras=n, phi_l_mm=phi, phi_t_mm=phi_t, s_cm=s)
            if a.as_cm2 <= 0.04 * ac + 1e-9:
                candidatos.append(a)
        if not candidatos:
            break                         # mais barras só aumentam a área
        if not resiste(candidatos[-1]):
            continue
        lo, hi = 0, len(candidatos) - 1
        while lo < hi:
            meio = (lo + hi) // 2
            if resiste(candidatos[meio]):
                hi = meio
            else:
                lo = meio + 1
        for a in candidatos[lo:]:
            if resiste(a) and all(v.ok for v in itens(a)):
                return a
    return None
