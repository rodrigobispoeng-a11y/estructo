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
  deformação imposta de 17.3.5.2.2: As = k·kc·fct,ef·Act/σs, metade em cada face (D-818).
- Fissuração (ELS-W, combinação frequente): wk de 17.3.3.2 ≤ limite de estanqueidade (critério, padrão 0,10 mm,
  D-817; NBR 6118, 13.4.2 pede limites menores que a Tab. 13.4 sem dar o valor). σs no estádio II pela mesma
  partição da flexo-tração, com z = d − x/3 da flexão.
- Barra: a de menor área por metro que atende ELU, mínimos e wk, de `BITOLAS` a cada 2,5 cm entre 10 cm e min(20 cm;
  2h) (20.1).
- Cortante: VSd = máx |q| na direção, contra VRd1 (19.4.1) com a menor das armaduras das duas faces e σcp = −Nd/h
  na tração (a favor da segurança).
d = h − c − Ø_transversal − Ø/2: toda barra tomada na camada interna (a favor da segurança).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.fundacoes.muros.motor import dimensionamento as dm
from estructo.fundacoes.muros.motor.armadura import area_por_metro
from estructo.piscinas import analise as an

BITOLAS = (8.0, 10.0, 12.5, 16.0, 20.0)
PASSO = 0.025
S_MIN = 0.10


@dataclass(frozen=True)
class CriteriosDimensionamento:
    """Critérios `piscinas_*` (Central de critérios, categoria Piscinas)."""
    fyk: float = 500.0             # MPa (CA-50)
    gama_c: float = 1.4
    gama_s: float = 1.15
    cobrimento: float = 0.045      # m: CAA IV (Tab. 7.2, nota c: reservatórios), laje; D-817
    wk_limite: float = 0.10        # mm (estanqueidade, D-817)
    retracao: bool = True          # armadura de 17.3.5.2.2 (D-818)
    kc_retracao: float = 1.0       # tração pura (17.3.5.2.2)
    fct_ef: float = 3.0            # MPa: 17.3.5.2.2, sem a idade da fissuração definida
    sigma_s_retracao: float | None = None   # MPa; None = fyk (D-818)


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

    @property
    def atende(self) -> bool:
        return all(a.barra is not None for a in self.armaduras) and all(c.atende for c in self.cortantes)


# ------------------------------------------------------------------------------------------------- seção


def as_flexo_tracao(Md: float, Nd: float, b: float, h: float, d: float, fck: float, fyk: float, gama_c: float,
                    gama_s: float) -> float | None:
    """As da face tracionada (m²/m) para Md ≥ 0 (traciona esta face) e Nd (tração > 0; compressão desprezada).
    None se o concreto não resiste (x/d acima do limite ou bloco insuficiente)."""
    Md = max(Md, 0.0)
    Nd = max(Nd, 0.0)
    fyd = fyk / gama_s * 1000.0
    ys = d - h / 2.0
    if Md <= Nd * ys + 1e-12:
        if Nd <= 0:
            return 0.0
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
    if M <= N * ys + 1e-12:
        return (N / 2.0 + M / (2.0 * ys)) / As if N > 0 else 0.0
    x = dm.estadio_ii(M - N * ys, 1.0, d, As)["x"]
    return (M - N * ys) / (As * (d - x / 3.0)) + N / As


def wk_face(M: float, N: float, h: float, d: float, barra: Barra, fck: float, fyk: float) -> float:
    """wk (mm), NBR 6118:2023, 17.3.3.2 (motor do muro)."""
    As = barra.area / 1e4
    sig = sigma_s_servico(M, N, h, d, As) / 1000.0
    if sig <= 0:
        return 0.0
    acri = dm.area_critica(barra.diametro, barra.espacamento, h, d)
    rho_r = math.pi * (barra.diametro / 1000.0) ** 2 / 4.0 / acri
    return dm.abertura_fissuras(barra.diametro, sig, rho_r, dm.eta1(fyk), dm.fctm(fck))["wk"]


def k_retracao(h: float) -> float:
    """k de 17.3.5.2.2 a) (deformação intrínseca, seção retangular): 0,8 até 0,3 m, 0,5 a partir de 0,8 m, linear."""
    if h <= 0.3:
        return 0.8
    if h >= 0.8:
        return 0.5
    return 0.8 - 0.3 * (h - 0.3) / 0.5


def as_retracao(h: float, crit: CriteriosDimensionamento) -> float:
    """As por face (m²/m), NBR 6118:2023, 17.3.5.2.2: As = k·kc·fct,ef·Act/σs com Act = h (seção toda tracionada,
    kc = 1), dividida igualmente entre as duas faces (D-818)."""
    sig = crit.sigma_s_retracao or crit.fyk
    return k_retracao(h) * crit.kc_retracao * crit.fct_ef * h / sig / 2.0


def barras_candidatas(h: float):
    smax = min(0.20, 2.0 * h)
    out = []
    for phi in BITOLAS:
        if phi / 1000.0 > h / 8.0 + 1e-9:          # 20.1: Ø ≤ h/8
            continue
        s = S_MIN
        while s <= smax + 1e-9:
            out.append(Barra(phi, round(s, 4)))
            s += PASSO
    return sorted(out, key=lambda b: (b.area, -b.espacamento, b.diametro))


# ------------------------------------------------------------------------------------------------- piscina


def _wood_armer(el: np.ndarray, direcao: str, sinal: float) -> tuple[np.ndarray, np.ndarray]:
    i_m, i_n = (0, 3) if direcao == "a" else (1, 4)
    m = sinal * el[:, i_m] + np.abs(el[:, 2])
    n = el[:, i_n] + np.abs(el[:, 5])
    return m, n


def dimensionar(r: an.ResultadoPiscina, crit: CriteriosDimensionamento | None = None) -> DimensionamentoPiscina:
    crit = crit or CriteriosDimensionamento()
    fck = r.entrada.fck
    elu = [(c, r.combinar(c).elementos) for c in r.combinacoes if c.tipo == "ELU"]
    els = [(c, r.combinar(c).elementos) for c in r.combinacoes if c.tipo == "ELS-FREQ"]
    armaduras, cortantes = [], []
    for sup in r.malha.superficies:
        idx = np.array(sup.elementos, dtype=int)
        if idx.size == 0:
            continue
        h = sup.espessura
        rot_mais = sup.face_mais if sup.face_mais != "+n" else "+"
        rot_menos = {"interna": "externa", "externa": "interna", "superior": "inferior"}.get(sup.face_mais, "−")
        candidatas = barras_candidatas(h)
        if not candidatas:
            raise an.PiscinaInvalida(f"{sup.nome}: espessura pequena demais para Ø8 (20.1)")
        phi_t = candidatas[0].diametro
        as_min = dm.rho_min(fck, crit.fyk, crit.gama_c, crit.gama_s) * h
        as_ret = as_retracao(h, crit) if crit.retracao else 0.0
        por_dir = {}
        for direcao in ("a", "b"):
            for face, sinal, rot in (("+", 1.0, rot_mais), ("−", -1.0, rot_menos)):
                # ELU: pico de As nas combinações e elementos, com o Ø provisório da menor candidata
                as_max, pico = 0.0, {}
                avisos = []
                for comb, el in elu:
                    m, n = _wood_armer(el[idx], direcao, sinal)
                    for j in range(len(idx)):
                        if m[j] <= 0 and n[j] <= 0:
                            continue
                        d = h - crit.cobrimento - phi_t / 1000.0 - phi_t / 2000.0
                        a = as_flexo_tracao(m[j], n[j], 1.0, h, d, fck, crit.fyk, crit.gama_c, crit.gama_s)
                        if a is None:
                            avisos.append(f"{sup.nome}: seção insuficiente (x/d acima do limite) em {comb.nome}")
                            a = math.inf
                        if a > as_max:
                            as_max = a
                            pico = {"elemento": int(idx[j]), "combinacao": comb.nome, "Md": float(m[j]),
                                    "Nd": float(n[j])}
                # ELS: pior par (M, N) por elemento para a verificação de wk
                pares = []
                for comb, el in els:
                    m, n = _wood_armer(el[idx], direcao, sinal)
                    for j in range(len(idx)):
                        if m[j] > 0 or n[j] > 0:
                            pares.append((float(m[j]), float(n[j]), comb.nome, int(idx[j])))
                pares.sort(key=lambda p: -(p[0] + p[1] * h / 2))
                pares = pares[:40]
                nec = max(as_max * 1e4, as_min * 1e4, as_ret * 1e4)
                escolhida, wk_esc, pico_els = None, 0.0, {}
                for b in candidatas:
                    if b.area < nec - 1e-9:
                        continue
                    d = h - crit.cobrimento - phi_t / 1000.0 - b.diametro / 2000.0
                    if pico:                                         # no pico, com o d da bitola real
                        a_real = as_flexo_tracao(pico["Md"], pico["Nd"], 1.0, h, d, fck, crit.fyk, crit.gama_c,
                                                 crit.gama_s)
                        if a_real is None or b.area < a_real * 1e4 - 1e-9:
                            continue
                    pior, pp = 0.0, {}
                    for M, N, nome, k in pares:
                        w = wk_face(M, N, h, d, b, fck, crit.fyk)
                        if w > pior:
                            pior, pp = w, {"elemento": k, "combinacao": nome, "M": M, "N": N}
                    if pior <= crit.wk_limite + 1e-9:
                        escolhida, wk_esc, pico_els = b, pior, pp
                        break
                if escolhida is None:
                    avisos.append(f"{sup.nome}: nenhuma barra atende ELU e wk ≤ {crit.wk_limite:g} mm "
                                  f"(aumentar a espessura)")
                af = ArmaduraFace(sup.nome, direcao, face, rot, as_max * 1e4 if math.isfinite(as_max) else math.inf,
                                  as_min * 1e4, as_ret * 1e4, escolhida, wk_esc, pico, pico_els, sorted(set(avisos)))
                armaduras.append(af)
                por_dir.setdefault(direcao, []).append(af)
        for direcao in ("a", "b"):
            iq = 6 if direcao == "a" else 7
            i_n = 3 if direcao == "a" else 4
            vsd, pico = 0.0, {}
            for comb, el in elu:
                q = np.abs(el[idx, iq])
                j = int(np.argmax(q))
                if q[j] > vsd:
                    vsd = float(q[j])
                    pico = {"elemento": int(idx[j]), "combinacao": comb.nome, "Nd": float(el[idx[j], i_n])}
            faces = por_dir[direcao]
            as1 = min((f.barra.area if f.barra else f.as_nec) for f in faces) / 1e4
            d = h - crit.cobrimento - phi_t / 1000.0 - phi_t / 2000.0
            sigma_cp = -max(pico.get("Nd", 0.0), 0.0) / h
            v = dm.vrd1_laje(d, as1, fck, crit.gama_c, sigma_cp=sigma_cp)
            cortantes.append(CortanteSuperficie(sup.nome, direcao, vsd, v["VRd1"], pico))
    return DimensionamentoPiscina(armaduras, cortantes)
