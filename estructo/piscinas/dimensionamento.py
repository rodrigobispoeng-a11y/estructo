"""PS.2: dimensionamento das paredes e lajes da piscina (faixa de 1 m), com os esforços de `piscinas.analise`. Sem Qt.

Reaproveita o motor do muro (MuroCalc portado, `fundacoes.muros.motor.dimensionamento`): flexão simples
(`flexao_simples`), VRd1 (`vrd1_laje`), estádio II (`estadio_ii`), wk (`abertura_fissuras`, `area_critica`) e ρmín
(`rho_min`). Aqui ficam só a flexo-tração, a armadura de retração e a escolha da barra.

Por superfície (cada parede e cada laje), direção (a: horizontal na parede, x na laje; b: vertical na parede, y na
laje) e face («+» e «−», `analise.Superficie.face_mais`), a envoltória nos elementos e nas combinações:
- Momento de cálculo com o volvente pelo método de Wood e Armer na forma simplificada: m*a+ = ma + |mab| e
  m*a− = ma − |mab| (Wood, R. H., «The reinforcement of slabs in accordance with a pre-determined field of moments»,
  *Concrete* 2, 1968; Park e Gamble, *Reinforced Concrete Slabs*, 2.ª ed., 2000, seção 6.6). O mesmo com n e |nab|
  para a tração de membrana (tração > 0).
- Flexo-tração (Fusco, *Estruturas de Concreto: Solicitações Normais*, 1981, cap. 7; armaduras nas duas faces a ±ys do
  centro, ys = d − h/2):
  - grande excentricidade (Md > Nd·ys): As1 = (Md − Nd·ys)/(fyd·z) + Nd/fyd, z da flexão simples com Md − Nd·ys;
  - pequena (Md ≤ Nd·ys): T1 = Nd/2 + Md/(2·ys), As1 = T1/fyd (as duas faces tracionadas).
  Compressão de membrana desprezada (Nd < 0 → 0), a favor da segurança (D-817).
- Armadura mínima: ρmín·h por face (Tab. 17.3, NBR 6118:2023, 17.3.5.2.1) e, com a estanqueidade, a armadura de
  deformação imposta de 17.3.5.2.2: As = k·kc·fct,ef·Act/σs, metade em cada face, com σs ≤ fyk E o wk dessa σs ≤ o
  limite da estanqueidade, barra a barra (D-818); fct,ef = máx(fctm; 3 MPa).
- Fissuração (ELS-W, combinação frequente): wk de 17.3.3.2 ≤ limite de estanqueidade (critério, padrão 0,10 mm,
  D-817; NBR 6118, 13.4.2 pede limites menores que a Tab. 13.4 sem dar o valor). σs no estádio II pela mesma
  partição da flexo-tração, com z = d − x/3 da flexão.
- Barra: a de menor área por metro que atende ELU, mínimos e wk, de `BITOLAS` a cada 2,5 cm entre 10 cm e min(20 cm;
  2h) (20.1).
- Cortante: elemento a elemento e combinação a combinação, |q| contra VRd1 (19.4.1) com a menor das armaduras das
  duas faces e σcp = −(n + |nab|)/h do próprio elemento na tração.
- d = h − c − Ø_transversal − Ø/2: toda barra na camada interna, com o Ø real da outra direção (iterado) e o
  cobrimento da face: 5,0 cm nas faces em contato com o solo (externa da parede, inferior do fundo) e 4,5 cm nas
  faces com água (Tab. 7.2, CAA IV, D-817).
- Frentes de Pareto (M, N): As e σs crescem com M e N, então o pior caso de ELU e de wk está na frente.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.fundacoes.muros.motor import dimensionamento as dm
from estructo.fundacoes.muros.motor.armadura import area_por_metro
from estructo.piscinas import analise as an

BITOLAS = (8.0, 10.0, 12.5, 16.0, 20.0)
BITOLAS_RESERVATORIO = (5.0, 6.3, *BITOLAS)      # RS.1: a malha mínima da tampa e das paredes do reservatório (D-2688)
ESPACAMENTOS_RESERVATORIO = (0.075, 0.10, 0.15, 0.20)     # m, D-2688
PASSO = 0.025
S_MIN = 0.10


@dataclass(frozen=True)
class CriteriosDimensionamento:
    """Critérios `piscinas_*` (Central de critérios, categoria Piscinas)."""
    fyk: float = 500.0             # MPa (CA-50)
    gama_c: float = 1.4
    gama_s: float = 1.15
    cobrimento: float = 0.045      # m: CAA IV (Tab. 7.2, nota c: reservatórios), laje; faces com água; D-817
    cobrimento_solo: float = 0.050 # m: Tab. 7.2, elementos em contato com o solo; faces externa e inferior; D-817
    wk_limite: float = 0.10        # mm (estanqueidade, D-817), quando `wk_pela_altura` é False
    wk_pela_altura: bool = True    # EN 1992-3, tab. 7.105: wk pela razão altura d'água/espessura (D-817)
    retracao: bool = True          # armadura de 17.3.5.2.2 (D-818)
    kc_retracao: float = 1.0       # tração pura (17.3.5.2.2)
    fct_ef: float = 3.0            # MPa: 17.3.5.2.2, mínimo sem a idade da fissuração definida; usa máx(fctm, este)
    sigma_s_retracao: float | None = None   # MPa; None = fyk (D-818)
    bitolas: tuple[float, ...] = BITOLAS
    espacamentos: tuple[float, ...] = ()    # m: só estes espaçamentos (D-2688); vazio = todos, a cada `PASSO`
    momento_no_eixo: bool = False  # momento dos encontros levado ao eixo da peça que chega (D-2689)


@dataclass
class Barra:
    diametro: float    # mm
    espacamento: float # m

    @property
    def area(self) -> float:
        """cm²/m"""
        return area_por_metro(self.diametro, self.espacamento)

    def __str__(self) -> str:
        return f"ø{self.diametro:g} c/{self.espacamento * 100:g}"


@dataclass
class ArmaduraFace:
    superficie: str
    direcao: str            # "a" ou "b"
    face: str               # "+" ou "−"
    rotulo: str             # «interna», «externa», «superior», «inferior»
    as_elu: float           # cm²/m
    as_min: float
    as_retracao: float
    barra: Barra | None
    wk: float               # mm (frequente)
    pico_elu: dict = field(default_factory=dict)
    pico_els: dict = field(default_factory=dict)
    avisos: list[str] = field(default_factory=list)
    wk_limite: float = 0.10     # mm, o da superfície
    adotada: bool = False       # barra escolhida pelo usuário (RS.1), conferida aqui
    atende: bool = True         # falso só quando a barra adotada não basta

    @property
    def as_nec(self) -> float:
        return max(self.as_elu, self.as_min, self.as_retracao)


@dataclass
class CortanteSuperficie:
    superficie: str
    direcao: str
    vsd: float              # kN/m
    vrd1: float             # kN/m
    pico: dict

    @property
    def atende(self) -> bool:
        return self.vsd <= self.vrd1 + 1e-9


@dataclass
class DimensionamentoPiscina:
    armaduras: list[ArmaduraFace]
    cortantes: list[CortanteSuperficie]
    vigas_parede: list = field(default_factory=list)     # `viga_parede.VigaParede`, uma por parede do reservatório

    @property
    def atende(self) -> bool:
        return (all(a.barra is not None and a.atende for a in self.armaduras) and all(c.atende for c in self.cortantes)
                and all(v.atende for v in self.vigas_parede))


# ------------------------------------------------------------------------------------------------- seção


def as_flexo_tracao(Md: float, Nd: float, b: float, h: float, d: float, fck: float, fyk: float, gama_c: float,
                    gama_s: float) -> float | None:
    """As da face tracionada (m²/m) para Md ≥ 0 (traciona esta face) e Nd (tração > 0; compressão desprezada).
    None se o concreto não resiste (x/d acima do limite ou bloco insuficiente)."""
    Md = max(Md, 0.0)
    Nd = max(Nd, 0.0)
    fyd = fyk / gama_s * 1000.0
    # laje fina de cobrimento grande (tampa): a barra passa do meio da seção (ys < 0), não há binário entre as duas
    # malhas e a face leva a tração inteira, com o momento em torno da barra, Md + Nd·|ys| (RS.1)
    ys = d - h / 2.0
    if Md <= Nd * max(ys, 0.0) + 1e-12:
        if Nd <= 0:
            return 0.0
        if ys <= 0.0:
            return Nd / 2.0 / fyd
        return (Nd / 2.0 + Md / (2.0 * ys)) / fyd
    r = dm.flexao_simples(Md - Nd * ys, b, d, fck, fyk, gama_c, gama_s)
    if r["As"] is None or not r["ok"]:
        return None
    return r["As"] + Nd / fyd


def sigma_s_servico(M: float, N: float, h: float, d: float, As: float) -> float:
    """σs (kPa) no estádio II da face com M ≥ 0 e tração N ≥ 0, pela mesma partição da flexo-tração."""
    M, N = max(M, 0.0), max(N, 0.0)
    if As <= 0:
        return math.inf
    ys = d - h / 2.0
    if M <= N * max(ys, 0.0) + 1e-12:
        if ys <= 0.0:
            return N / 2.0 / As
        return (N / 2.0 + M / (2.0 * ys)) / As if N > 0 else 0.0
    x = dm.estadio_ii(M - N * ys, 1.0, d, As)["x"]
    return (M - N * ys) / (As * (d - x / 3.0)) + N / As


def wk_face(M: float, N: float, h: float, d: float, barra: Barra, fck: float, fyk: float) -> float:
    """wk (mm), NBR 6118:2023, 17.3.3.2 (motor do muro)."""
    return wk_por_sigma(sigma_s_servico(M, N, h, d, barra.area / 1e4) / 1000.0, h, d, barra, fck, fyk)


def k_retracao(h: float) -> float:
    """k de 17.3.5.2.2 a) (deformação intrínseca, seção retangular): 0,8 até 0,3 m, 0,5 a partir de 0,8 m, linear."""
    if h <= 0.3:
        return 0.8
    if h >= 0.8:
        return 0.5
    return 0.8 - 0.3 * (h - 0.3) / 0.5


def fct_efetivo(fck: float, crit: CriteriosDimensionamento) -> float:
    """fct,ef (MPa) de 17.3.5.2.2: sem a idade da fissuração, o item recomenda o mínimo de 3 MPa; com concreto de
    fctm maior (acima de ~C32), o fctm de 8.2.5 (`normas.materiais_6118`), a favor da segurança (revisão PS.2, A2)."""
    from estructo.normas import materiais_6118 as mat
    return max(crit.fct_ef, mat.resistencia_tracao_media(fck, "NBR 6118:2023"))


def as_retracao(h: float, crit: CriteriosDimensionamento, fck: float = 30.0) -> float:
    """As por face (m²/m), NBR 6118:2023, 17.3.5.2.2: As = k·kc·fct,ef·Act/σs com Act = h (seção toda tracionada,
    kc = 1) e σs = fyk (o mínimo absoluto), dividida igualmente entre as duas faces (D-818). O σs que atende o wk da
    estanqueidade é verificado barra a barra em `sigma_retracao` / `escolher_barra`."""
    sig = crit.sigma_s_retracao or crit.fyk
    return k_retracao(h) * crit.kc_retracao * fct_efetivo(fck, crit) * h / sig / 2.0


def sigma_retracao(h: float, as_face: float, crit: CriteriosDimensionamento, fck: float) -> float:
    """σs (MPa) logo após a fissura de deformação imposta com As por face (m²/m): σs = k·kc·fct,ef·Act/(2·As_face)
    (17.3.5.2.2 com a igualdade; revisão PS.2, A1)."""
    return k_retracao(h) * crit.kc_retracao * fct_efetivo(fck, crit) * h / (2.0 * as_face)


def wk_por_sigma(sigma_mpa: float, h: float, d: float, barra: Barra, fck: float, fyk: float) -> float:
    """wk (mm) de 17.3.3.2 para uma tensão σs dada (motor do muro)."""
    if sigma_mpa <= 0:
        return 0.0
    acri = dm.area_critica(barra.diametro, barra.espacamento, h, d)
    rho_r = math.pi * (barra.diametro / 1000.0) ** 2 / 4.0 / acri
    return dm.abertura_fissuras(barra.diametro, sigma_mpa, rho_r, dm.eta1(fyk), dm.fctm(fck))["wk"]


def barras_candidatas(h: float, bitolas=BITOLAS, espacamentos=()):
    """As barras possíveis na espessura `h`, da menor para a maior área. `espacamentos` (m): só estes, como a tabela de
    alojamento do programa de referência (D-2688); vazio = todos, a cada `PASSO`."""
    smax = min(0.20, 2.0 * h)
    out = []
    for phi in bitolas:
        if phi / 1000.0 > h / 8.0 + 1e-9:          # 20.1: Ø ≤ h/8
            continue
        if espacamentos:
            out += [Barra(phi, s) for s in espacamentos if s <= smax + 1e-9]
            continue
        s = S_MIN
        while s <= smax + 1e-9:
            out.append(Barra(phi, round(s, 4)))
            s += PASSO
    return sorted(out, key=lambda b: (b.area, -b.espacamento, b.diametro))


# ------------------------------------------------------------------------------------------------- piscina


def wk_estanqueidade(altura_agua: float, h: float) -> float:
    """wk máximo (mm) da classe de estanqueidade 1 da EN 1992-3:2006, 7.3.1 e tab. 7.105: 0,2 mm para hD/h ≤ 5 e
    0,05 mm para hD/h ≥ 35, linear entre os dois (hD = altura d'água sobre a seção, h = espessura). Referência
    adotada porque a NBR 6118:2023 (13.4.2 e 17.3.3) pede limite menor para a estanqueidade sem dar o valor (D-817)."""
    r = max(altura_agua, 0.0) / h
    if r <= 5.0:
        return 0.2
    if r >= 35.0:
        return 0.05
    return 0.2 - 0.15 * (r - 5.0) / 30.0


def wood_armer(ma: float, mb: float, mab: float, direcao: str, sinal: float) -> float:
    """m* da face (sinal +1: face «+», −1: face «−») na direção a ou b (Wood, 1968, forma simplificada k = 1):
    m*a+ = ma + |mab|, m*a− = −ma + |mab| (positivo = traciona a face pedida)."""
    m = ma if direcao == "a" else mb
    return sinal * m + abs(mab)


def _wood_armer(el: np.ndarray, direcao: str, sinal: float) -> tuple[np.ndarray, np.ndarray]:
    """`wood_armer` vetorizado nos elementos (colunas ma, mb, mab, na, nb, nab) e o mesmo critério para a força
    normal: n* = n + |nab| (revisão PS.2, B3: o teste confere elemento a elemento contra `wood_armer`)."""
    i_m, i_n = (0, 3) if direcao == "a" else (1, 4)
    m = sinal * el[:, i_m] + np.abs(el[:, 2])
    n = el[:, i_n] + np.abs(el[:, 5])
    return m, n


def extrapolacao_ao_eixo(malha: an.Malha, sup: an.Superficie) -> list[tuple[int, np.ndarray, np.ndarray, np.ndarray]]:
    """D-2689: nos encontros (parede com parede, fundo ou tampa), o esforço de casca é o do centro do elemento, a meia malha
    do eixo; o programa de referência dimensiona com o momento no eixo. Devolve, por direção (coluna 0 = ma, 1 = mb), os
    elementos do encontro, o vizinho de dentro e o fator: m no eixo = m + fator·(m − m do vizinho), reta pelos dois
    centros."""
    de_quem: dict[tuple[int, int], list[int]] = {}
    for k, nos in enumerate(malha.cascas):
        for i, j in zip(nos, (*nos[1:], nos[0])):
            de_quem.setdefault((min(i, j), max(i, j)), []).append(k)
    xyz = np.array(malha.nos, dtype=float)
    aqui = set(sup.elementos)
    saida = []
    for coluna, eixo in enumerate((np.array(sup.direcao_a), np.array(sup.direcao_b))):
        ks, vs, fs = [], [], []
        for k in sup.elementos:
            nos = malha.cascas[k]
            c = float(xyz[list(nos)].mean(axis=0) @ eixo)
            lados = [(n, (min(n), max(n))) for n in zip(nos, (*nos[1:], nos[0]))
                     if abs(float((xyz[n[1]] - xyz[n[0]]) @ eixo)) < 1e-6]          # os dois lados normais ao eixo
            for (i, _j), chave in lados:
                if all(q in aqui for q in de_quem[chave]):
                    continue                                       # borda livre ou meio da peça: nada a levar
                viz = next((q for _n, o in lados if o != chave for q in de_quem[o] if q != k and q in aqui), None)
                if viz is None:
                    continue
                cv = float(xyz[list(malha.cascas[viz])].mean(axis=0) @ eixo)
                ks.append(k)
                vs.append(viz)
                fs.append(abs(float(xyz[i] @ eixo) - c) / abs(c - cv))
        saida.append((coluna, np.array(ks, dtype=int), np.array(vs, dtype=int), np.array(fs)))
    return saida


def _no_eixo(el: np.ndarray, extrapolacao) -> np.ndarray:
    novo = el.copy()
    for coluna, ks, vs, fs in extrapolacao:
        if ks.size:
            novo[ks, coluna] = el[ks, coluna] + fs * (el[ks, coluna] - el[vs, coluna])
    return novo


def pareto(pares: list[tuple]) -> list[tuple]:
    """Pares (M, N, ...) não dominados: As e σs crescem com M e com N (propriedade conferida no teste), então o pior
    caso está sempre nesta frente (revisão PS.2, A10: sem cortar nos 40 primeiros)."""
    out, n_max = [], -math.inf
    for p in sorted(pares, key=lambda x: (-x[0], -x[1])):
        if p[1] > n_max + 1e-12:
            out.append(p)
            n_max = p[1]
    return out


def escolher_barra(h: float, c: float, phi_t: float, frente_elu, frente_els, fck: float,
                   crit: CriteriosDimensionamento, candidatas=None):
    """A barra de menor área por metro que atende: ELU na frente (M, N) com o d da própria bitola; ρmín·h; a
    deformação imposta com σs ≤ fyk e wk ≤ limite (17.3.5.2.2 e 17.3.3.2); wk ≤ limite em toda a frente frequente.
    Devolve (barra, wk frequente, pico ELS, as_elu cm²/m) ou (None, …)."""
    as_min = dm.rho_min(fck, crit.fyk, crit.gama_c, crit.gama_s) * h * 1e4
    ultimo_as = 0.0
    for b in (candidatas or barras_candidatas(h, crit.bitolas, crit.espacamentos)):
        d = h - c - phi_t / 1000.0 - b.diametro / 2000.0
        as_elu = 0.0
        for M, N, *_ in frente_elu:
            a = as_flexo_tracao(M, N, 1.0, h, d, fck, crit.fyk, crit.gama_c, crit.gama_s)
            as_elu = max(as_elu, math.inf if a is None else a * 1e4)
        ultimo_as = as_elu
        if b.area < max(as_elu, as_min) - 1e-9:
            continue
        if crit.retracao:
            sig = sigma_retracao(h, b.area / 1e4, crit, fck)
            if sig > crit.fyk + 1e-9 or wk_por_sigma(sig, h, d, b, fck, crit.fyk) > crit.wk_limite + 1e-9:
                continue
        pior, pp = 0.0, {}
        for M, N, nome, k in frente_els:
            w = wk_face(M, N, h, d, b, fck, crit.fyk)
            if w > pior:
                pior, pp = w, {"elemento": k, "combinacao": nome, "M": M, "N": N}
        if pior <= crit.wk_limite + 1e-9:
            return b, pior, pp, as_elu
    return None, 0.0, {}, ultimo_as


def _cobrimentos(r: an.ResultadoPiscina, sup: an.Superficie, faces, crit: CriteriosDimensionamento) -> dict:
    """Cobrimento de cada face: solo (externa da parede, inferior do fundo) ou água (D-817, revisão PS.2 A3)."""
    e = r.entrada
    solo = {"externa", "inferior"}
    if e.reservatorio:                       # RS.1: suspenso não toca o solo; a tampa só por cima, se enterrada
        if e.elevada:
            solo = set()
        elif sup.tipo == "tampa":
            t = next(t for t in e.tampas if t.nome == sup.nome)
            solo = {"superior"} if e.solo.cota_terreno > t.z_topo + 1e-6 else set()
    cob = {f: (crit.cobrimento_solo if rot in solo else crit.cobrimento) for f, _s, rot in faces}
    if e.reservatorio and not e.elevada:     # as formas das barras usam um cobrimento só nas duas faces, o maior
        cob = dict.fromkeys(cob, max(crit.cobrimento, crit.cobrimento_solo))
    # revisão PS.3b, B6: a face superior do fundo com abas sob o aterro toca o solo nas abas; a face tem um
    # cobrimento só, o maior (d menor, a favor da segurança; NBR 6118, tab. 7.2, contato com o solo)
    if sup.tipo == "laje" and any(r.malha.lado[k][1] == "exterior" for k in sup.elementos):
        cob = {f: (max(c_, crit.cobrimento_solo) if rot == "superior" else c_)
               for (f, _s, rot), c_ in zip(faces, cob.values())}
    return cob


def longe_dos_apoios(r: an.ResultadoPiscina, sup: an.Superficie, idx, d: float):
    """RS.1: os elementos em que o cortante do reservatório é conferido, com o centro a mais de d da face do elemento
    de apoio (NBR 6118:2023, 17.4.1.2.1 a): entre a face e a seção a d dela vale o cortante dessa seção). Sob a parede
    e no apoio pontual do suspenso, o esforço da casca é do nó, não da laje. Sem elemento que sobre, todos."""
    e, m = r.entrada, r.malha
    nos = np.array(m.nos)
    c = nos[np.array([m.cascas[k] for k in idx])].mean(axis=1)
    ok = np.ones(len(idx), dtype=bool)
    if sup.tipo == "parede":
        for lj in (*e.lajes, *e.tampas):
            ok &= (c[:, 2] >= lj.z_topo + d - 1e-9) | (c[:, 2] <= lj.z_fundo - d + 1e-9)
    for p in e.paredes:
        if p.nome == sup.nome:
            continue
        (xa, xb), (ya, yb) = sorted((p.p0[0], p.p1[0])), sorted((p.p0[1], p.p1[1]))
        f = p.espessura / 2 + d - 1e-9
        ok &= (c[:, 0] <= xa - f) | (c[:, 0] >= xb + f) | (c[:, 1] <= ya - f) | (c[:, 1] >= yb + f)
    return idx[ok] if ok.any() else idx


def conferir_adotada(h, c, phi_t, frente_elu, frente_els, fck, crit, barra: Barra):
    """(barra, wk, pico ELS, As ELU, atende) da barra que o usuário escolheu: a mesma conta de `escolher_barra`, sem
    trocar a barra quando ela não basta (RS.1)."""
    livre = replace(crit, wk_limite=math.inf, retracao=False)
    _b, wk, pico, as_elu = escolher_barra(h, c, phi_t, frente_elu, frente_els, fck, livre, [barra])
    ok = escolher_barra(h, c, phi_t, frente_elu, frente_els, fck, crit, [barra])[0] is not None
    if _b is None:                           # nem a área basta: o wk com ela mesma, para o usuário ver
        d = h - c - phi_t / 1000.0 - barra.diametro / 2000.0
        wk = max((wk_face(M, N, h, d, barra, fck, crit.fyk) for M, N, *_ in frente_els), default=0.0)
    return barra, wk, pico, as_elu, ok


def dimensionar(r: an.ResultadoPiscina, crit: CriteriosDimensionamento | None = None,
                adotadas: dict[str, Barra] | None = None) -> DimensionamentoPiscina:
    """`adotadas`: barras escolhidas pelo usuário, {"superfície|direção|rótulo da face": Barra} (RS.1)."""
    crit = crit or CriteriosDimensionamento()
    adotadas = adotadas or {}
    phi_max = max(crit.bitolas)
    fck = r.entrada.fck
    elu = [(c, r.combinar(c).elementos) for c in r.combinacoes if c.tipo == "ELU"]
    els = [(c, r.combinar(c).elementos) for c in r.combinacoes if c.tipo == "ELS-FREQ"]
    armaduras, cortantes, vigas = [], [], []
    elu_total, els_total = elu, els
    por_nome = {p.nome: p for p in r.entrada.paredes}
    for sup in r.malha.superficies:
        idx = np.array(sup.elementos, dtype=int)
        if idx.size == 0:
            continue
        h = sup.espessura
        elu, els = elu_total, els_total
        if r.entrada.reservatorio and sup.tipo == "parede":
            # o momento no plano da parede vai para as barras da viga-parede; na malha fica a tração média (D-2685)
            from estructo.piscinas import viga_parede as vp
            vigas.append(vp.dimensionar_viga_parede(r, sup, por_nome[sup.nome], elu_total, crit))

            def malha_sem_flexao(pares, idx=idx, sup=sup):
                out = []
                for c, el in pares:
                    novo = el.copy()
                    novo[idx] = vp.separar_membrana(r.malha, sup, idx, el[idx])[0]
                    out.append((c, novo))
                return out
            elu, els = malha_sem_flexao(elu_total), malha_sem_flexao(els_total)
        if crit.wk_pela_altura:
            zs = [r.malha.nos[i][2] for k in sup.elementos for i in r.malha.cascas[k]]
            crit_sup = replace(crit, wk_limite=wk_estanqueidade(r.entrada.nivel_agua - min(zs), h))
        else:
            crit_sup = crit
        rot_mais = sup.face_mais if sup.face_mais != "+n" else "+"
        rot_menos = {"interna": "externa", "externa": "interna", "superior": "inferior"}.get(sup.face_mais, "−")
        if not barras_candidatas(h, crit.bitolas, crit.espacamentos):
            raise an.PiscinaInvalida(f"{sup.nome}: espessura pequena demais para Ø{min(crit.bitolas):g} (20.1)")
        as_min = dm.rho_min(fck, crit.fyk, crit.gama_c, crit.gama_s) * h * 1e4
        as_ret = as_retracao(h, crit, fck) * 1e4 if crit.retracao else 0.0
        faces = (("+", 1.0, rot_mais), ("−", -1.0, rot_menos))
        if crit.momento_no_eixo:                   # o do centro do elemento continua na frente, ao lado do levado ao eixo
            ex = extrapolacao_ao_eixo(r.malha, sup)
            elu = [*elu, *((c, _no_eixo(el, ex)) for c, el in elu)]
            els = [*els, *((c, _no_eixo(el, ex)) for c, el in els)]
        frentes = {}
        for direcao in ("a", "b"):
            for face, sinal, rot in faces:
                pe, ps = [], []
                for comb, el in elu:
                    m, n = _wood_armer(el[idx], direcao, sinal)
                    pe += [(float(m[j]), float(n[j]), comb.nome, int(idx[j])) for j in range(len(idx))
                           if m[j] > 0 or n[j] > 0]
                for comb, el in els:
                    m, n = _wood_armer(el[idx], direcao, sinal)
                    ps += [(float(m[j]), float(n[j]), comb.nome, int(idx[j])) for j in range(len(idx))
                           if m[j] > 0 or n[j] > 0]
                frentes[(direcao, face)] = (pareto(pe), pareto(ps), rot)
        cob = _cobrimentos(r, sup, faces, crit)
        fixas = {(d_, f): adotadas.get(f"{sup.nome}|{d_}|{rot}") for d_ in ("a", "b") for f, _s, rot in faces}
        insuficiente: set = set()

        def escolher(chave, fe, fs, phi_t, h=h, cob=cob, crit_sup=crit_sup, fixas=fixas, insuf=insuficiente):
            fixa = fixas[chave]
            if fixa is None:
                return escolher_barra(h, cob[chave[1]], phi_t[chave], fe, fs, fck, crit_sup)
            *esc, ok = conferir_adotada(h, cob[chave[1]], phi_t[chave], fe, fs, fck, crit_sup, fixa)
            (insuf.discard if ok else insuf.add)(chave)
            return tuple(esc)
        # d com a barra real da outra direção na mesma face (revisão PS.2, A6): até estabilizar
        phi_t = {(d_, f): 8.0 for d_ in ("a", "b") for f, _s, _r in faces}
        escolha = {}
        mudou = False
        for volta in range(12):
            mudou = False
            for chave, (fe, fs, _rot) in frentes.items():
                escolha[chave] = escolher(chave, fe, fs, phi_t)
            for (d_, f), (b, *_r) in escolha.items():
                outra = ("b" if d_ == "a" else "a", f)
                novo = escolha[outra][0].diametro if escolha[outra][0] else phi_max
                if volta >= 3:        # as duas direções trocando de bitola sem parar: fica a maior já usada (RS.5)
                    novo = max(novo, phi_t[(d_, f)])
                if novo != phi_t[(d_, f)]:
                    phi_t[(d_, f)] = novo
                    mudou = True
            if not mudou:
                break
        if mudou:      # revisão B4: sem convergir, a escolha final com o maior φt de cada face (d a favor da segurança)
            for chave in phi_t:
                phi_t[chave] = phi_max
            for chave, (fe, fs, _rot) in frentes.items():
                escolha[chave] = escolher(chave, fe, fs, phi_t)
        if r.entrada.reservatorio and sup.tipo == "parede":       # a mesma vertical nas duas faces, a maior (D-2686)
            f1, f2 = (("b", f) for f, _s, _r in faces)
            b1, b2 = escolha[f1][0], escolha[f2][0]
            if fixas[f1] is None and fixas[f2] is None and None not in (b1, b2) and str(b1) != str(b2):
                menor, maior = (f1, b2) if (b2.area, b2.diametro) > (b1.area, b1.diametro) else (f2, b1)
                fe, fs, _rot = frentes[menor]
                *esc, ok = conferir_adotada(h, cob[menor[1]], phi_t[menor], fe, fs, fck, crit_sup, maior)
                if ok:
                    escolha[menor] = tuple(esc)
        for (direcao, face), (fe, _fs, rot) in frentes.items():
            b, wk, pico_els, as_elu = escolha[(direcao, face)]
            pico = {}
            if fe:
                M, N, nome, k = fe[0]
                pico = {"elemento": k, "combinacao": nome, "Md": M, "Nd": N}
            avisos = []
            if b is None:
                avisos.append(f"{sup.nome}: nenhuma barra atende ELU, mínimos e wk ≤ {crit_sup.wk_limite:g} mm "
                              f"(aumentar a espessura)")
            if (direcao, face) in insuficiente:
                avisos.append(f"{sup.nome} {direcao} {rot}: a barra adotada {b} não atende "
                              f"(As = {b.area:.2f} cm²/m, necessário {max(as_elu, as_min, as_ret):.2f}; "
                              f"wk = {wk:.3f} mm, limite {crit_sup.wk_limite:g})".replace(".", ","))
            armaduras.append(ArmaduraFace(sup.nome, direcao, face, rot, as_elu, as_min, as_ret, b, wk, pico,
                                          pico_els, avisos, crit_sup.wk_limite, fixas[(direcao, face)] is not None,
                                          (direcao, face) not in insuficiente))
        idx_sup = idx
        # cortante elemento a elemento, com o Nd do próprio elemento e da própria combinação (revisão PS.2, A5)
        for direcao in ("a", "b"):
            iq, i_n = (6, 3) if direcao == "a" else (7, 4)
            areas = [escolha[(direcao, f)][0].area if escolha[(direcao, f)][0] else 0.0 for f, _s, _r in faces]
            as1 = min(areas) / 1e4
            c_max = max(cob.values())
            phi = max(phi_t[(direcao, f)] for f, _s, _r in faces)            # a outra direção, por fora
            phi_p = max((escolha[(direcao, f)][0].diametro for f, _s, _r in faces if escolha[(direcao, f)][0]),
                        default=phi_max)                             # a própria (revisão B5)
            d = h - c_max - phi / 1000.0 - phi_p / 2000.0
            base = dm.vrd1_laje(d, as1, fck, crit.gama_c)["VRd1"]
            pior, vsd, vrd, pico = -1.0, 0.0, base, {}
            idx = longe_dos_apoios(r, sup, idx_sup, d) if r.entrada.reservatorio else idx_sup
            for comb, el in elu:
                q = np.abs(el[idx, iq])
                nd = np.maximum(el[idx, i_n] + np.abs(el[idx, 5]), 0.0)
                v = base - 0.15 * nd / h * d                      # 19.4.1: + 0,15·σcp·bw·d, σcp = −Nd/Ac
                razao = np.where(v > 0, q / np.maximum(v, 1e-9), np.inf)
                j = int(np.argmax(razao))
                if razao[j] > pior:
                    pior, vsd, vrd = float(razao[j]), float(q[j]), float(v[j])
                    pico = {"elemento": int(idx[j]), "combinacao": comb.nome, "Nd": float(nd[j])}
            cortantes.append(CortanteSuperficie(sup.nome, direcao, vsd, vrd, pico))
    return DimensionamentoPiscina(armaduras, cortantes, vigas)
