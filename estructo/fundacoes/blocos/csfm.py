"""Q.5h1: CSFM 2D (campos de tensão compatíveis) como método de comparação dos blocos. Sem Qt; kN, m, MPa (fck, fyk).

Referência: KAUFMANN, W.; MATA-FALCÓN, J.; WEBER, M.; GALKOVSKI, T.; THOMA, D. T.; et al. *Compatible Stress Field
Design of Structural Concrete: Principles and Validation*. ETH Zurich / IDEA StatiCa, 2020 (ISBN 978-3-906916-95-8),
cap. 3 (o livro fica em privado/LIVROS; aqui só os números das equações).

Hipóteses do método (3.2): fissuras fictícias rotacionais sem escorregamento; concreto sem tração (σc1 = 0) e com
direções principais de tensão e de deformação coincidentes; armadura com a tensão na fissura σsr e a deformação média
εm (enrijecimento à tração pelo modelo do tirante fissurado, TCM).

Leis (cap. 3.3):
- concreto à compressão: parábola-retângulo (n = 2, εc2 = 2 ‰) com patamar plástico sem limite (como o padrão do
  livro, 3.3.1) e resistência efetiva fcd,ef = kc2·ηfc·αcc·fck/γc (eq. 3.1), ηfc = (30/fck)^(1/3) ≤ 1; a deformação
  de pico acompanha a redução (Fig. 3.1c, kc·εc2);
- kc2(ε1): o livro só dá o gráfico (Fig. 3.1e), «generalização da proposta do fib Model Code 2010 sem o limite 0,65».
  D-708 a (decidida pelo Eng. Rodrigo em 30/11/2026): a curva «considered» do livro, digitalizada da Fig. 3.1e
  (pontos de 1 ‰ a 8 ‰, interpolação linear) e, depois de 8 ‰, a lei do MC2010 sem o limite 0,65, 1/(1,2 + 55·ε1);
- armadura: bilinear com encruamento (fyd, ftd, εud) e TCM (eq. 3.2 e 3.3, λ = 0,67, τb0 = 2·fctm, τb1 = fctm) para
  ρef ≥ ρcr (eq. 3.5); abaixo de ρcr (modelo de arrancamento, POM, eq. 3.6) usa a barra nua (mais deformável);
- aderência perfeita (o modelo de ancoragem com elementos de aderência, 3.6.5, fica para depois).

Elementos finitos (3.6.5): quadrilátero bilinear de estado plano de tensões com 2 × 2 pontos de Gauss; matriz da eq.
3.12 nas direções principais (módulos secantes E1, E3) e rotação para os eixos globais; barras como elementos de treliça
embutidos (deformação da barra pela interpolação do deslocamento do concreto). Solução: controle de carga com Newton
(rigidez secante no concreto, tangente na armadura) e busca linear; a carga última é a maior carga com equilíbrio
(divergência = colapso, 3.6.7) que não passa dos critérios de parada do livro (3.6.7: deformação do concreto de 5 % na
compressão e 7 % na tração, armadura em ft na fissura; D-711).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from estructo.normas import materiais_6118 as mt

EPS_C2 = 0.002                      # EN 1992-1-1, 3.1.7 (n = 2), parábola-retângulo do livro (3.3.1)
RIGIDEZ_MIN = 1e-4                # piso dos módulos secantes (fração de Ec) só na matriz de rigidez; as tensões
                                    # seguem σc1 = 0 (3.2), então o equilíbrio convergido não depende dele
# kc2(ε1): pontos da curva «considered» da Fig. 3.1e lidos a 400 dpi (D-708 a); 1,0 até 1 ‰; depois de 8 ‰,
# min(0,603; 1/(1,2 + 55·ε1)) (a lei do MC2010 sem o limite cruza 0,603 em 8,3 ‰: contínua e decrescente)
KC2_EPS = (0.0, 0.001, 0.002, 0.003, 0.004, 0.005, 0.006, 0.008)
KC2_VAL = (1.0, 1.0, 0.895, 0.808, 0.738, 0.685, 0.636, 0.603)


# --------------------------------------------------------------------------------------------------- materiais
def eta_fc(fck: float) -> float:
    """Eq. 3.1 (fib MC2010): ηfc = (30/fck)^(1/3) ≤ 1, fck em MPa."""
    return min(1.0, (30.0 / fck) ** (1.0 / 3.0))


def kc2(eps1: float) -> float:
    """Redução da resistência pela tração transversal: curva «considered» da Fig. 3.1e, digitalizada (D-708 a, decidida
    em 30/11/2026): interpolação linear dos pontos lidos (KC2_EPS, KC2_VAL) até 8 ‰; depois, min(0,603; 1/(1,2 + 55·ε1)),
    a lei do fib MC2010 sem o limite 0,65. Compressão biaxial (ε1 ≤ 0) dá 1."""
    return float(_kc2_vet(np.array([eps1]))[0])


def _kc2_vet(eps1: np.ndarray) -> np.ndarray:
    e1 = np.maximum(eps1, 0.0)
    tabela = np.interp(e1, KC2_EPS, KC2_VAL)
    cauda = np.minimum(KC2_VAL[-1], 1.0 / (1.2 + 55.0 * e1))
    return np.where(e1 <= KC2_EPS[-1], tabela, cauda)


@dataclass(frozen=True)
class Concreto:
    fck: float                      # MPa
    gama_c: float = 1.4             # NBR 6118:2023, 12.4.1 (o livro usa 1,5 do EN 1992-1-1)
    alfa_cc: float = 0.85           # NBR 6118:2023, 17.2.2 (αc); o livro usa 1,0
    Ec: float | None = None         # MPa; None = Ecs da NBR 6118:2023, 8.2.8 (granito, αE = 1,0)
    fctm: float | None = None       # MPa; None = 0,3·fck^(2/3) (NBR 6118:2023, 8.2.5)
    eta: bool = True                # aplicar ηfc (eq. 3.1); o livro aplica com o patamar sem limite

    @property
    def fcd(self) -> float:
        return self.alfa_cc * (eta_fc(self.fck) if self.eta else 1.0) * self.fck / self.gama_c

    @property
    def E(self) -> float:
        if self.Ec is not None:
            return self.Ec
        return mt.ecs(self.fck)                             # NBR 6118:2023, 8.2.8 (granito, αE = 1,0)

    @property
    def fct(self) -> float:
        return self.fctm if self.fctm is not None else mt.resistencia_tracao_media(self.fck, "NBR 6118:2023")

    def tensao(self, eps3: float, eps1: float) -> float:
        """σc3 (MPa, compressão positiva) para a deformação de compressão eps3 (> 0 encurta) e a principal de tração
        eps1: parábola-retângulo com fcd,ef = kc2·fcd e pico em kc2·εc2 (Fig. 3.1c), patamar sem limite."""
        if eps3 <= 0.0:
            return 0.0
        k = kc2(eps1)
        f = k * self.fcd
        e_pk = k * EPS_C2
        if eps3 >= e_pk:
            return f
        r = eps3 / e_pk
        return f * (1.0 - (1.0 - r) ** 2)


@dataclass(frozen=True)
class Aco:
    fyk: float = 500.0              # MPa
    ftk: float = 540.0              # MPa (ftk/fyk = 1,08, CA-50 da NBR 7480)
    eps_uk: float = 0.05
    Es: float = 200000.0            # MPa
    gama_s: float = 1.15
    lam: float = 0.67               # λ do espaçamento médio de fissuras (3.3.4)

    @property
    def fyd(self) -> float:
        return self.fyk / self.gama_s

    @property
    def ftd(self) -> float:
        return self.ftk / self.gama_s

    @property
    def Esh(self) -> float:
        """Módulo de encruamento (texto da eq. 3.3): (ft − fy)/(εu − fy/Es)."""
        return (self.ftd - self.fyd) / (self.eps_uk - self.fyd / self.Es)

    def nua(self, eps: float) -> float:
        """Barra nua bilinear (Fig. 3.1d, «bare steel»), tração e compressão."""
        s = math.copysign(1.0, eps)
        e = abs(eps)
        ey = self.fyd / self.Es
        if e <= ey:
            return eps * self.Es
        return s * min(self.ftd, self.fyd + self.Esh * (e - ey))


def rho_cr(fct: float, fy: float, n: float) -> float:
    """Eq. 3.5: ρcr = fct/(fy − (n − 1)·fct), n = Es/Ec."""
    return fct / (fy - (n - 1.0) * fct)


DIST_GRUPO = 0.10                   # m, barras paralelas mais próximas que isto têm o mesmo espaçamento de fissuras
                                    # (texto da Fig. 3.3: 100 mm é o limite padrão do livro)


def phi_c_ef(phi: float, ft: float, fct: float) -> float:
    """Eq. 3.4: diâmetro da maior área de concreto que a barra ativa à tração, Øc,eff = Ø·√(ft/fct)."""
    return phi * math.sqrt(ft / fct)


def rho_ef_linhas(cotas, phis, areas, limites: tuple[float, float], ft: float, fct: float, largura: float,
                  n_largura=None, dist_grupo: float = DIST_GRUPO) -> list[float]:
    """Q.5h5: ρef de linhas de barras paralelas numa seção (Fig. 3.3, passos i a iv), na direção normal às linhas:
    (i) cada linha ativa uma faixa de altura Øc,eff (eq. 3.4) centrada nela; (ii) a vizinha corta a faixa no meio
    do caminho (simetria das tensões entre barras); a face corta a faixa e, pela condição do cobrimento da
    Fig. 3.3b, o outro lado fica com a mesma distância (a área além dela é desprezada: faixa de 2·c junto à face,
    D-713); (iii) a área é a altura × a largura (`largura`, ou n·Øc,eff se `n_largura` der as barras na largura e
    isso for menor); (iv) linhas a menos de `dist_grupo` formam um grupo que reparte a área total com Ø/ρef
    constante (mesmo espaçamento de fissuras, eq. 3.2). Cotas em m, áreas em m² por linha; devolve ρef por linha."""
    lo, hi = limites
    ordem = sorted(range(len(cotas)), key=lambda k: cotas[k])
    z = [cotas[k] for k in ordem]
    alt, larg = {}, {}
    for pos, k in enumerate(ordem):
        r = phi_c_ef(phis[k], ft, fct) / 2
        baixo = min(r, z[pos] - lo)
        cima = min(r, hi - z[pos])
        if pos > 0:
            baixo = min(baixo, (z[pos] - z[pos - 1]) / 2)
        if pos < len(z) - 1:
            cima = min(cima, (z[pos + 1] - z[pos]) / 2)
        if z[pos] - lo < r:                             # a face corta por baixo: o lado de cima fica com o cobrimento
            cima = min(cima, z[pos] - lo)
        if hi - z[pos] < r:
            baixo = min(baixo, hi - z[pos])
        alt[k] = max(baixo + cima, 0.0)
        n = None if n_largura is None else n_largura[k]
        larg[k] = largura if n is None else min(largura, n * 2 * r)
    rho = [0.0] * len(cotas)
    grupo = [ordem[0]] if ordem else []
    for pos in range(1, len(ordem) + 1):
        if pos < len(ordem) and z[pos] - z[pos - 1] <= dist_grupo + 1e-12:
            grupo.append(ordem[pos])
            continue
        a_tot = sum(alt[k] * larg[k] for k in grupo)
        soma = sum(areas[k] / phis[k] for k in grupo)
        for k in grupo:
            ak = a_tot * (areas[k] / phis[k]) / soma
            rho[k] = areas[k] / ak if ak > 0 else float("inf")
        if pos < len(ordem):
            grupo = [ordem[pos]]
    return rho


def sr0(phi: float, fct: float, rho: float) -> float:
    """Eq. 3.2: sr0 = Ø·fct·(1 − ρef)/(2·τb0·ρef), τb0 = 2·fct. φ em m, resultado em m."""
    return phi * fct * (1.0 - rho) / (2.0 * 2.0 * fct * rho)


def eps_m_tcm(sigma_sr: float, aco: Aco, fct: float, phi: float, rho: float, Ec: float | None = None) -> float:
    """Eq. 3.3 (Marti et al., 1998): deformação média do tirante fissurado em função da tensão na fissura σsr (MPa),
    sr = λ·sr0, τb0 = 2·fct, τb1 = fct, com os valores de cálculo da armadura (fy = fyd, ft = ftd).

    Com Ec, o início é regularizado (HIPÓTESE D-708 b): a eq. 3.3 dá εm ≤ 0 até σ0 = τb0·sr/Ø (o «salto» do ramo
    inicial da Fig. 3.2d); aqui um trecho reto vai da origem ao ponto da eq. 3.3 com εm = fct/Ec (deformação de
    fissuração), o que mantém a rigidez finita para o método de Newton e só muda cargas abaixo de σ0 + Es·fct/Ec."""
    if Ec is not None:
        e_cr = fct / Ec
        s1 = aco.Es * e_cr + 2.0 * fct * aco.lam * sr0(phi, fct, rho) / phi
        if sigma_sr <= s1:
            return sigma_sr * e_cr / s1
    Es, fy, Esh = aco.Es, aco.fyd, aco.Esh
    tb0, tb1 = 2.0 * fct, fct
    sr = aco.lam * sr0(phi, fct, rho)
    ey = fy / Es
    if sigma_sr <= fy:
        return sigma_sr / Es - tb0 * sr / (Es * phi)
    lim = fy + 2.0 * tb1 * sr / phi
    if sigma_sr <= lim:
        d = sigma_sr - fy
        return (d * d * phi / (4.0 * Esh * tb1 * sr) * (1.0 - Esh * tb0 / (Es * tb1))
                + d / Es * tb0 / tb1 + (ey - tb0 * sr / (Es * phi)))
    return fy / Es + (sigma_sr - fy) / Esh - tb1 * sr / (Esh * phi)


@dataclass(frozen=True)
class Barra:
    """Barra (ou camada de barras) embutida, reta de p0 a p1 (m), área total As (m²) na espessura, bitola φ (m) e
    taxa efetiva ρef do tirante (Fig. 3.3; None = barra nua, sem enrijecimento à tração)."""
    p0: tuple[float, float]
    p1: tuple[float, float]
    As: float
    phi: float
    rho_ef: float | None = None


def tensao_barra(eps: float, aco: Aco, fct: float, Ec: float, b: Barra) -> float:
    """σsr (MPa) da barra para a deformação média eps: TCM invertido (bisseção) na tração com ρef ≥ ρcr; barra nua na
    compressão, sem ρef ou abaixo de ρcr (POM simplificado, mais deformável)."""
    if eps <= 0.0 or b.rho_ef is None or b.rho_ef < rho_cr(fct, aco.fyd, aco.Es / Ec):
        return aco.nua(eps)
    f = lambda s: eps_m_tcm(s, aco, fct, b.phi, b.rho_ef, Ec) - eps
    if f(aco.ftd) <= 0.0:
        return aco.ftd
    lo, hi = 0.0, aco.ftd
    if f(lo) >= 0.0:
        return 0.0
    for _ in range(60):
        m = 0.5 * (lo + hi)
        if f(m) > 0.0:
            hi = m
        else:
            lo = m
    return 0.5 * (lo + hi)


# --------------------------------------------------------------------------------------------- malha e modelo
@dataclass
class Modelo:
    """Malha retangular estruturada (linhas xs, ys) de quadriláteros Q4; `ativo[i, j]` liga o elemento entre xs[i] e
    xs[i+1], ys[j] e ys[j+1]; `material[i, j]`: 0 = concreto, 1 = placa elástica (aço, apoios e aplicação de carga);
    espessura t (m)."""
    xs: np.ndarray
    ys: np.ndarray
    t: float
    concreto: Concreto
    aco: Aco
    ativo: np.ndarray | None = None
    material: np.ndarray | None = None
    barras: list[Barra] = field(default_factory=list)
    E_placa: float = 210000.0       # MPa
    fixos: dict[int, float] = field(default_factory=dict)   # gl → deslocamento imposto (m)
    cargas: np.ndarray | None = None                        # forças de referência por gl (kN)

    def __post_init__(self):
        self.xs = np.asarray(self.xs, float)
        self.ys = np.asarray(self.ys, float)
        nx, ny = len(self.xs) - 1, len(self.ys) - 1
        if self.ativo is None:
            self.ativo = np.ones((nx, ny), bool)
        if self.material is None:
            self.material = np.zeros((nx, ny), int)
        if self.cargas is None:
            self.cargas = np.zeros(2 * self.n_nos)

    ndim = 2

    @property
    def n_nos(self) -> int:
        return len(self.xs) * len(self.ys)

    def no(self, i: int, j: int) -> int:
        return i * len(self.ys) + j

    def no_mais_proximo(self, x: float, y: float) -> int:
        return self.no(int(np.argmin(abs(self.xs - x))), int(np.argmin(abs(self.ys - y))))

    def nos_na_reta(self, x0, y0, x1, y1, tol=1e-9) -> list[int]:
        """Nós da malha no segmento horizontal ou vertical de (x0, y0) a (x1, y1)."""
        out = []
        for i, x in enumerate(self.xs):
            for j, y in enumerate(self.ys):
                if (min(x0, x1) - tol <= x <= max(x0, x1) + tol and min(y0, y1) - tol <= y <= max(y0, y1) + tol):
                    out.append(self.no(i, j))
        return out

    def carga_distribuida(self, nos: list[int], q: float, direcao: int):
        """Força total q (kN) repartida entre os nós de uma linha pela área de influência (trapézios)."""
        pts = sorted(nos, key=lambda n: (self.xs[n // len(self.ys)], self.ys[n % len(self.ys)]))
        coords = np.array([(self.xs[n // len(self.ys)], self.ys[n % len(self.ys)]) for n in pts])
        s = np.r_[0.0, np.cumsum(np.hypot(*np.diff(coords, axis=0).T))]
        w = np.zeros(len(pts))
        w[:-1] += np.diff(s) / 2
        w[1:] += np.diff(s) / 2
        w /= w.sum()
        for n, wi in zip(pts, w):
            self.cargas[2 * n + direcao] += q * wi


_G = (-1 / math.sqrt(3), 1 / math.sqrt(3))


def _dN(xi, eta):
    dxi = np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)]) / 4
    deta = np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)]) / 4
    return dxi, deta


@dataclass
class _Elem:
    gl: np.ndarray                  # 8 graus de liberdade
    Bs: list                        # 4 matrizes B (3 × 8)
    w: list                         # pesos × det J × t (m³)
    placa: bool


@dataclass
class _Seg:
    gl: np.ndarray
    b: list                         # vetores b (8): ε = b·u
    w: list                         # pesos × comprimento (m)
    barra: Barra


@dataclass
class Resultado:
    fator: float                    # fator de carga último (carga última = fator × cargas de referência)
    u: np.ndarray
    convergiu_ate: list[float]
    sigma_barras: list[float]       # MPa, tensão máxima (na fissura) por barra no último equilíbrio
    kc2_min: float
    motivo: str = ""
    curva: list = field(default_factory=list)   # controle por deslocamento: (fator, reação em kN)
    reacao_max: float = 0.0                       # kN, pico da reação no controle por deslocamento
    estados: list = field(default_factory=list)   # (carga ou fator, u) de cada passo equilibrado, com `guardar`

    @property
    def parou_por_criterio(self) -> bool:
        """O cálculo terminou num critério de parada do livro (3.6.7, D-711)."""
        return self.motivo.startswith("critério de parada")

    def colapso(self, queda: float = 0.95) -> bool:
        """Fim por colapso, não por falha de convergência: a reação caiu abaixo de `queda` × pico depois dele ou um
        critério de parada do livro (3.6.7) foi atingido."""
        pico = self.reacao_max or max((r for _, r in self.curva), default=0.0)
        return self.parou_por_criterio or (bool(self.curva) and self.curva[-1][1] < queda * pico)


def _montar(m: Modelo):
    ny1 = len(m.ys)
    elems: list[_Elem] = []
    for i in range(len(m.xs) - 1):
        for j in range(len(m.ys) - 1):
            if not m.ativo[i, j]:
                continue
            nos = [i * ny1 + j, (i + 1) * ny1 + j, (i + 1) * ny1 + j + 1, i * ny1 + j + 1]
            a, b = m.xs[i + 1] - m.xs[i], m.ys[j + 1] - m.ys[j]
            Bs, w = [], []
            for xi in _G:
                for et in _G:
                    dxi, deta = _dN(xi, et)
                    dx, dy = dxi * 2 / a, deta * 2 / b
                    B = np.zeros((3, 8))
                    B[0, 0::2], B[1, 1::2] = dx, dy
                    B[2, 0::2], B[2, 1::2] = dy, dx
                    Bs.append(B)
                    w.append(a * b / 4 * m.t)
            gl = np.array([[2 * n, 2 * n + 1] for n in nos]).ravel()
            elems.append(_Elem(gl, Bs, w, bool(m.material[i, j] == 1)))
    segs: list[_Seg] = []
    for bar in m.barras:
        p0, p1 = np.array(bar.p0, float), np.array(bar.p1, float)
        L = float(np.linalg.norm(p1 - p0))
        tvec = (p1 - p0) / L
        cortes = {0.0, 1.0}
        for arr, k in ((m.xs, 0), (m.ys, 1)):
            if abs(p1[k] - p0[k]) > 1e-12:
                for c in arr:
                    s = (c - p0[k]) / (p1[k] - p0[k])
                    if 0.0 < s < 1.0:
                        cortes.add(float(s))
        cortes = sorted(cortes)
        for s0, s1 in zip(cortes[:-1], cortes[1:]):
            if s1 - s0 < 1e-9:
                continue
            mid = p0 + (p1 - p0) * (s0 + s1) / 2
            i = int(np.clip(np.searchsorted(m.xs, mid[0]) - 1, 0, len(m.xs) - 2))
            j = int(np.clip(np.searchsorted(m.ys, mid[1]) - 1, 0, len(m.ys) - 2))
            if not m.ativo[i, j]:
                raise ValueError(f"barra fora do concreto em ({mid[0]:.3f}, {mid[1]:.3f})")
            nos = [i * ny1 + j, (i + 1) * ny1 + j, (i + 1) * ny1 + j + 1, i * ny1 + j + 1]
            a, bb = m.xs[i + 1] - m.xs[i], m.ys[j + 1] - m.ys[j]
            bs, ws = [], []
            lseg = (s1 - s0) * L
            for g in (-1 / math.sqrt(3), 1 / math.sqrt(3)):
                pt = p0 + (p1 - p0) * ((s0 + s1) / 2 + g * (s1 - s0) / 2)
                xi = 2 * (pt[0] - m.xs[i]) / a - 1
                et = 2 * (pt[1] - m.ys[j]) / bb - 1
                dxi, deta = _dN(xi, et)
                dx, dy = dxi * 2 / a, deta * 2 / bb
                bvec = np.zeros(8)
                bvec[0::2] = tvec[0] * (tvec[0] * dx + tvec[1] * dy)
                bvec[1::2] = tvec[1] * (tvec[0] * dx + tvec[1] * dy)
                bs.append(bvec)
                ws.append(lseg / 2)
            gl = np.array([[2 * n, 2 * n + 1] for n in nos]).ravel()
            segs.append(_Seg(gl, bs, ws, bar))
    return elems, segs


# ------------------------------------------------------------------------------------------------ Q.5h4: 3D
@dataclass
class Modelo3D:
    """Malha estruturada de hexaedros H8 (linhas xs, ys, zs); `ativo[i, j, k]` e `material[i, j, k]` como no 2D
    (0 = concreto, 1 = placa de aço elástica). As barras são retas no espaço (`Barra` com pontos (x, y, z))."""
    xs: np.ndarray
    ys: np.ndarray
    zs: np.ndarray
    concreto: Concreto
    aco: Aco
    ativo: np.ndarray | None = None
    material: np.ndarray | None = None
    barras: list[Barra] = field(default_factory=list)
    E_placa: float = 210000.0       # MPa
    fixos: dict[int, float] = field(default_factory=dict)
    cargas: np.ndarray | None = None

    ndim = 3

    def __post_init__(self):
        self.xs, self.ys, self.zs = (np.asarray(v, float) for v in (self.xs, self.ys, self.zs))
        forma = (len(self.xs) - 1, len(self.ys) - 1, len(self.zs) - 1)
        if self.ativo is None:
            self.ativo = np.ones(forma, bool)
        if self.material is None:
            self.material = np.zeros(forma, int)
        if self.cargas is None:
            self.cargas = np.zeros(3 * self.n_nos)

    @property
    def n_nos(self) -> int:
        return len(self.xs) * len(self.ys) * len(self.zs)

    def no(self, i: int, j: int, k: int) -> int:
        return (i * len(self.ys) + j) * len(self.zs) + k

    def coord(self, n: int) -> tuple[float, float, float]:
        nz, ny = len(self.zs), len(self.ys)
        return float(self.xs[n // (ny * nz)]), float(self.ys[(n // nz) % ny]), float(self.zs[n % nz])

    def no_mais_proximo(self, x: float, y: float, z: float) -> int:
        return self.no(int(np.argmin(abs(self.xs - x))), int(np.argmin(abs(self.ys - y))),
                       int(np.argmin(abs(self.zs - z))))

    def nos_na_caixa(self, p0, p1, tol=1e-9) -> list[int]:
        """Nós da malha dentro da caixa de cantos p0 e p1 (inclusive as faces)."""
        dentro = [np.nonzero((a >= min(u, v) - tol) & (a <= max(u, v) + tol))[0]
                  for a, u, v in zip((self.xs, self.ys, self.zs), p0, p1)]
        return [self.no(i, j, k) for i in dentro[0] for j in dentro[1] for k in dentro[2]]


_H8 = np.array([(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)],
               float)


def _dN3(xi, eta, ze):
    """Derivadas das funções de forma do H8 em (ξ, η, ζ): matriz 3 × 8."""
    a = _H8
    return np.array([a[:, 0] * (1 + a[:, 1] * eta) * (1 + a[:, 2] * ze),
                     a[:, 1] * (1 + a[:, 0] * xi) * (1 + a[:, 2] * ze),
                     a[:, 2] * (1 + a[:, 0] * xi) * (1 + a[:, 1] * eta)]) / 8


def _nos_h8(m: Modelo3D, i, j, k):
    return [m.no(i + (1 if a > 0 else 0), j + (1 if b > 0 else 0), k + (1 if c_ > 0 else 0)) for a, b, c_ in _H8]


def _montar_3d(m: Modelo3D):
    """Elementos H8 (2 × 2 × 2 pontos de Gauss; ε = (εx, εy, εz, γyz, γxz, γxy)) e segmentos das barras embutidas,
    cortados nos planos da malha, com 2 pontos de Gauss por segmento (aderência perfeita, como o 2D)."""
    elems: list[_Elem] = []
    for i, j, k in zip(*np.nonzero(m.ativo)):
        a, b, c_ = m.xs[i + 1] - m.xs[i], m.ys[j + 1] - m.ys[j], m.zs[k + 1] - m.zs[k]
        Bs, w = [], []
        for xi in _G:
            for et in _G:
                for ze in _G:
                    d = _dN3(xi, et, ze) * np.array([[2 / a], [2 / b], [2 / c_]])
                    B = np.zeros((6, 24))
                    B[0, 0::3], B[1, 1::3], B[2, 2::3] = d[0], d[1], d[2]
                    B[3, 1::3], B[3, 2::3] = d[2], d[1]
                    B[4, 0::3], B[4, 2::3] = d[2], d[0]
                    B[5, 0::3], B[5, 1::3] = d[1], d[0]
                    Bs.append(B)
                    w.append(a * b * c_ / 8)
        nos = _nos_h8(m, i, j, k)
        gl = np.array([[3 * n, 3 * n + 1, 3 * n + 2] for n in nos]).ravel()
        elems.append(_Elem(gl, Bs, w, bool(m.material[i, j, k] == 1)))
    segs: list[_Seg] = []
    for bar in m.barras:
        p0, p1 = np.array(bar.p0, float), np.array(bar.p1, float)
        L = float(np.linalg.norm(p1 - p0))
        tvec = (p1 - p0) / L
        cortes = {0.0, 1.0}
        for arr, kk in ((m.xs, 0), (m.ys, 1), (m.zs, 2)):
            if abs(p1[kk] - p0[kk]) > 1e-12:
                for cc in arr:
                    t_ = (cc - p0[kk]) / (p1[kk] - p0[kk])
                    if 0.0 < t_ < 1.0:
                        cortes.add(float(t_))
        cortes = sorted(cortes)
        for s0, s1 in zip(cortes[:-1], cortes[1:]):
            if s1 - s0 < 1e-9:
                continue
            mid = p0 + (p1 - p0) * (s0 + s1) / 2
            idx = [int(np.clip(np.searchsorted(arr, mid[kk]) - 1, 0, len(arr) - 2))
                   for kk, arr in enumerate((m.xs, m.ys, m.zs))]
            i, j, k = idx
            if not m.ativo[i, j, k]:
                raise ValueError(f"barra fora do concreto em ({mid[0]:.3f}, {mid[1]:.3f}, {mid[2]:.3f})")
            lados = np.array([m.xs[i + 1] - m.xs[i], m.ys[j + 1] - m.ys[j], m.zs[k + 1] - m.zs[k]])
            orig = np.array([m.xs[i], m.ys[j], m.zs[k]])
            bs, ws = [], []
            lseg = (s1 - s0) * L
            for g in _G:
                pt = p0 + (p1 - p0) * ((s0 + s1) / 2 + g * (s1 - s0) / 2)
                nat = 2 * (pt - orig) / lados - 1
                d = _dN3(*nat) * (2 / lados)[:, None]          # ∂N/∂x, ∂N/∂y, ∂N/∂z (3 × 8)
                dt = tvec @ d                                  # derivada ao longo da barra
                bvec = np.zeros(24)
                for kk in range(3):
                    bvec[kk::3] = tvec[kk] * dt
                bs.append(bvec)
                ws.append(lseg / 2)
            nos = _nos_h8(m, i, j, k)
            gl = np.array([[3 * n, 3 * n + 1, 3 * n + 2] for n in nos]).ravel()
            segs.append(_Seg(gl, bs, ws, bar))
    return elems, segs


def _concreto_vet_3d(eps: np.ndarray, c: Concreto, Ec: float):
    """3D da lei do 2D (`_concreto_vet`): direções principais de ε (fissuras rotacionais); a tração principal não
    resiste (σ = 0); cada compressão principal pela parábola-retângulo com o kc2 da maior tração principal ε1 (Fig.
    3.1e; o livro só traz o 2D: a extensão ao 3D é a da D-711, decidida em 05/12/2026 contra 27 ensaios de blocos); matriz secante nas direções
    principais (módulos σi/εi e (σi − σj)/(2(εi − εj))) girada para x, y, z, com o piso RIGIDEZ_MIN·Ec."""
    n = len(eps)
    E = np.empty((n, 3, 3))
    E[:, 0, 0], E[:, 1, 1], E[:, 2, 2] = eps[:, 0], eps[:, 1], eps[:, 2]
    E[:, 1, 2] = E[:, 2, 1] = eps[:, 3] / 2
    E[:, 0, 2] = E[:, 2, 0] = eps[:, 4] / 2
    E[:, 0, 1] = E[:, 1, 0] = eps[:, 5] / 2
    ev, Q = np.linalg.eigh(E)                           # ε principais em ordem crescente; colunas de Q
    e1 = np.maximum(ev[:, 2], 0.0)                      # maior tração principal
    s_c, k = _tensao_concreto_vet(c, -ev, np.repeat(e1[:, None], 3, axis=1))
    sp = np.where(ev < 0.0, -s_c, 0.0)                  # σ principais (MPa), tração = 0
    k = k[:, 0]
    er = RIGIDEZ_MIN * Ec
    with np.errstate(divide="ignore", invalid="ignore"):
        Ei = np.where(np.abs(ev) > 1e-14, sp / ev, np.where(ev <= 0.0, Ec, er))
    Ei = np.maximum(Ei, er)
    pares = ((1, 2), (0, 2), (0, 1))                    # γ23, γ13, γ12 (ordem de Voigt yz, xz, xy)
    G = np.empty((n, 3))
    for q, (a, b) in enumerate(pares):
        de = ev[:, a] - ev[:, b]
        with np.errstate(divide="ignore", invalid="ignore"):
            G[:, q] = np.where(np.abs(de) > 1e-14, (sp[:, a] - sp[:, b]) / (2 * de),
                               0.5 * np.minimum(Ei[:, a], Ei[:, b]))
    G = np.maximum(G, er)
    # T: ε' (Voigt, γ de engenharia) = T·ε, com ε'_ij = Σ Q_ai Q_bj ε_ab
    T = np.empty((n, 6, 6))
    for r in range(3):
        q = Q[:, :, r]
        T[:, r] = np.stack([q[:, 0] ** 2, q[:, 1] ** 2, q[:, 2] ** 2, q[:, 1] * q[:, 2], q[:, 0] * q[:, 2],
                            q[:, 0] * q[:, 1]], axis=1)
    for r, (a, b) in enumerate(pares):
        qa, qb = Q[:, :, a], Q[:, :, b]
        T[:, 3 + r] = np.stack([2 * qa[:, 0] * qb[:, 0], 2 * qa[:, 1] * qb[:, 1], 2 * qa[:, 2] * qb[:, 2],
                                qa[:, 1] * qb[:, 2] + qa[:, 2] * qb[:, 1], qa[:, 0] * qb[:, 2] + qa[:, 2] * qb[:, 0],
                                qa[:, 0] * qb[:, 1] + qa[:, 1] * qb[:, 0]], axis=1)
    Dp = np.zeros((n, 6, 6))
    for r in range(3):
        Dp[:, r, r] = Ei[:, r]
        Dp[:, 3 + r, 3 + r] = G[:, r]
    D = T.transpose(0, 2, 1) @ Dp @ T
    sig = np.einsum("nji,nj->ni", T[:, :3, :], sp)      # σ = Tᵀ·σ' (σ' só com as normais principais)
    return sig, D, k


def _tensao_concreto_vet(c: Concreto, eps3: np.ndarray, eps1: np.ndarray) -> np.ndarray:
    """Versão vetorizada de Concreto.tensao (mesma lei; kc2 da Fig. 3.1e digitalizada, D-708 a)."""
    k = _kc2_vet(eps1)
    r = np.clip(eps3 / (k * EPS_C2), 0.0, 1.0)
    return np.where(eps3 <= 0.0, 0.0, k * c.fcd * (1.0 - (1.0 - r) ** 2)), k


def _concreto_vet(eps: np.ndarray, c: Concreto, Ec: float):
    """(σ global em MPa (n × 3), D secante (n × 3 × 3) em MPa, kc2 (n)) nos pontos de Gauss: direções principais de
    ε (fissuras rotacionais, θσ = θε), σ1 = 0 (só um módulo residual para a estabilidade numérica), σ3 da
    parábola-retângulo com kc2(ε1); matriz secante da eq. 3.12 nas direções principais, girada para x, y, com o piso
    RIGIDEZ_MIN·Ec nos módulos (só na rigidez, para o Newton não achar mecanismo no concreto fissurado)."""
    ex, ey, gxy = eps[:, 0], eps[:, 1], eps[:, 2]
    cm = (ex + ey) / 2
    r = np.hypot((ex - ey) / 2, gxy / 2)
    e1, e3 = cm + r, cm - r
    th = 0.5 * np.arctan2(gxy, ex - ey)                 # direção de ε1
    s3c, k = _tensao_concreto_vet(c, -e3, e1)
    s3 = -s3c
    s1c, _ = _tensao_concreto_vet(c, -e1, np.zeros_like(e1))
    s1 = np.where(e1 > 0.0, 0.0, -s1c)                  # σc1 = 0 (3.2); e1 ≤ 0: compressão biaxial pela lei do concreto
    er = RIGIDEZ_MIN * Ec
    with np.errstate(divide="ignore", invalid="ignore"):
        E1 = np.where(np.abs(e1) > 1e-14, s1 / e1, np.where(e1 <= 0.0, Ec, er))
        E3 = np.where(np.abs(e3) > 1e-14, s3 / e3, Ec)
        E1, E3 = np.maximum(E1, er), np.maximum(E3, er)
        G = np.where(e1 - e3 > 1e-14, (s1 - s3) / (2.0 * (e1 - e3)), 0.5 * np.minimum(E1, E3))
    G = np.maximum(G, er)
    co, si = np.cos(th), np.sin(th)
    n = len(ex)
    T = np.empty((n, 3, 3))                             # ε' = T·ε com γ de engenharia
    T[:, 0, 0], T[:, 0, 1], T[:, 0, 2] = co * co, si * si, co * si
    T[:, 1, 0], T[:, 1, 1], T[:, 1, 2] = si * si, co * co, -co * si
    T[:, 2, 0], T[:, 2, 1], T[:, 2, 2] = -2 * co * si, 2 * co * si, co * co - si * si
    Dp = np.zeros((n, 3, 3))
    Dp[:, 0, 0], Dp[:, 1, 1], Dp[:, 2, 2] = E1, E3, G
    D = np.einsum("nji,njk,nkl->nil", T, Dp, T)
    sig = np.stack([s1 * co * co + s3 * si * si, s1 * si * si + s3 * co * co, (s1 - s3) * co * si], axis=1)
    return sig, D, k


def _eps_m_tcm_vet(s, aco: Aco, fct: float, phi, rho, Ec: float):
    """Eq. 3.3 vetorizada, com o início regularizado (ver eps_m_tcm)."""
    Es, fy, Esh = aco.Es, aco.fyd, aco.Esh
    tb0, tb1 = 2.0 * fct, fct
    sr = aco.lam * phi * fct * (1.0 - rho) / (2.0 * tb0 * rho)
    ey = fy / Es
    e_cr = fct / Ec
    s1 = Es * e_cr + tb0 * sr / phi
    d = s - fy
    r0 = s * e_cr / s1
    r1 = s / Es - tb0 * sr / (Es * phi)
    r2 = d * d * phi / (4.0 * Esh * tb1 * sr) * (1.0 - Esh * tb0 / (Es * tb1)) + d / Es * tb0 / tb1 + (ey - tb0 * sr / (Es * phi))
    r3 = fy / Es + d / Esh - tb1 * sr / (Esh * phi)
    return np.where(s <= s1, r0, np.where(s <= fy, r1, np.where(s <= fy + 2.0 * tb1 * sr / phi, r2, r3)))


def _tensao_barras_vet(eps, aco: Aco, fct: float, Ec: float, phi, rho, tcm):
    """σsr (MPa) nos pontos das barras: TCM invertido por bisseção onde `tcm` e ε > 0; barra nua no resto."""
    ey = aco.fyd / aco.Es
    e = np.abs(eps)
    nua = np.sign(eps) * np.where(e <= ey, e * aco.Es, np.minimum(aco.ftd, aco.fyd + aco.Esh * (e - ey)))
    usar = tcm & (eps > 0.0)
    if not usar.any():
        return nua
    ep, ph, rh = eps[usar], phi[usar], rho[usar]
    lo, hi = np.zeros_like(ep), np.full_like(ep, aco.ftd)
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        acima = _eps_m_tcm_vet(mid, aco, fct, ph, rh, Ec) > ep
        hi = np.where(acima, mid, hi)
        lo = np.where(acima, lo, mid)
    s = 0.5 * (lo + hi)
    s = np.where(_eps_m_tcm_vet(np.full_like(ep, aco.ftd), aco, fct, ph, rh, Ec) <= ep, aco.ftd, s)
    s = np.where(_eps_m_tcm_vet(np.zeros_like(ep), aco, fct, ph, rh, Ec) >= ep, 0.0, s)
    out = nua.copy()
    out[usar] = s
    return out


QUEDA_PASSOS = 4
# critérios de parada do livro (3.6.7, padrão do IDEA StatiCa Detail): deformação principal do concreto de 5 % na
# compressão e 7 % na tração (nos pontos de Gauss) e tensão da armadura na fissura igual a ft (com o γ, 3.5.1)
EPS_PARADA_COMPRESSAO = 0.05
EPS_PARADA_TRACAO = 0.07


def _principais(eps: np.ndarray) -> np.ndarray:
    """Deformações principais (crescentes) dos pontos de Gauss: 2D (εx, εy, γxy) ou 3D (Voigt, γ de engenharia)."""
    if eps.shape[1] == 3:
        cm = (eps[:, 0] + eps[:, 1]) / 2
        r = np.hypot((eps[:, 0] - eps[:, 1]) / 2, eps[:, 2] / 2)
        return np.stack([cm - r, cm + r], axis=1)
    E = np.empty((len(eps), 3, 3))
    E[:, 0, 0], E[:, 1, 1], E[:, 2, 2] = eps[:, 0], eps[:, 1], eps[:, 2]
    E[:, 1, 2] = E[:, 2, 1] = eps[:, 3] / 2
    E[:, 0, 2] = E[:, 2, 0] = eps[:, 4] / 2
    E[:, 0, 1] = E[:, 1, 0] = eps[:, 5] / 2
    return np.linalg.eigvalsh(E)


def calcular(m: Modelo, passos: int = 20, tol: float = 1e-4, max_iter: int = 100, fator_max: float = 10.0,
             precisao: float = 0.002, deslocamento: dict[int, float] | None = None,
             carga_generalizada: np.ndarray | None = None, desloc_ref: float = 0.0002,
             placas_rigidas: list | None = None, parada: bool = True, guardar: bool = False) -> Resultado:
    """Fator de carga último por controle de carga (3.6.7): sobe o fator em passos; um passo que não equilibra é
    dividido ao meio; para quando o passo fica menor que `precisao` (relativo ao último fator equilibrado). Cada passo
    é resolvido pelo método de Newton com a rigidez secante (3.6.5).

    Com `deslocamento` (gl → deslocamento de referência, m), o controle passa a ser por deslocamento imposto: o fator
    multiplica esses deslocamentos (as cargas de `m.cargas` ficam fixas, normalmente zero) e o resultado traz a curva
    reação × fator e a reação máxima (`reacao_max`, kN, soma das reações nos gl impostos, no sentido do deslocamento).
    Separa o colapso (a reação cai depois do pico) da falha de convergência do controle de carga. Para quando a reação
    cai abaixo de 85 % do pico por QUEDA_PASSOS passos seguidos sem voltar a subir (a queda da primeira fissuração se
    recupera) ou o passo fica menor que `precisao`.

    Q.5h5: com `carga_generalizada` (vetor de forças por gl para P = 1 kN, ex.: vários pilares com cargas
    proporcionais), o controle é pelo deslocamento generalizado Δ = c·u, c = f/Σ|f| (média dos deslocamentos dos gl
    carregados, pesada pela força, no sentido dela): a cada passo Δ = fator·`desloc_ref` e P é incógnita (sistema
    orlado de Batoz e Dhatt, 1979: K·du₁ = r, K·v = f, dP = −c·du₁/c·v, du = du₁ + dP·v, com o vínculo sempre
    satisfeito); a reação é P (kN, a carga total); para com a reação abaixo de 97 % do pico por QUEDA_PASSOS passos
    seguidos descendo (o ramo descendente com a placa carregada por força é suave). `placas_rigidas` (lista de (gl
    em z, coeficientes (1, x − xp, y − yp) por gl)): cada placa se move como plano rígido (3 incógnitas), e a carga
    dela entra pelas resultantes (Tᵀ·f: N e momentos).

    D-711 (05/12/2026): com `parada` (padrão), os critérios de parada do livro (3.6.7): o passo que leva um ponto de
    Gauss além de EPS_PARADA_COMPRESSAO ou EPS_PARADA_TRACAO, ou uma barra à tensão ftd na fissura, é descartado e
    dividido ao meio (bisseção) até a precisão; a carga última é a do último passo aceito."""
    if carga_generalizada is not None and deslocamento:
        raise ValueError("use deslocamento imposto ou carga generalizada, não os dois")
    if hasattr(m, "montar"):                            # malha qualquer de quadriláteros (`estructo.mef.csfm`)
        elems, segs = m.montar()
    else:
        elems, segs = _montar(m) if m.ndim == 2 else _montar_3d(m)
    ndof = m.ndim * m.n_nos
    c, aco = m.concreto, m.aco
    Ec, fct = c.E, c.fct
    # pontos de Gauss do concreto
    con = [e for e in elems if not e.placa]
    ns, ne = (3, 8) if m.ndim == 2 else (6, 24)          # componentes de ε e gl por elemento (Q4 ou H8)
    npg = 4 if m.ndim == 2 else 8                       # pontos de Gauss por elemento
    Bc = np.array([B for e in con for B in e.Bs]).reshape(-1, ns, ne)
    wc = 1000.0 * np.array([w for e in con for w in e.w])          # MPa·m³ → kN·m
    glc = np.repeat(np.array([e.gl for e in con]).reshape(-1, ne), npg, axis=0)
    concreto_vet = _concreto_vet if m.ndim == 2 else _concreto_vet_3d
    # placas elásticas (ν = 0,3): rigidez constante (estado plano de tensão no 2D; isótropo no 3D)
    nu = 0.3
    if m.ndim == 2:
        Dpl = m.E_placa / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    else:
        lm, mu = m.E_placa * nu / ((1 + nu) * (1 - 2 * nu)), m.E_placa / (2 * (1 + nu))
        Dpl = np.diag([2 * mu] * 3 + [mu] * 3) + np.pad(np.full((3, 3), lm), ((0, 3), (0, 3)))
    rp, cp, vp = [], [], []
    for e in elems:
        if e.placa:
            Ke = sum(1000.0 * w * (B.T @ Dpl @ B) for B, w in zip(e.Bs, e.w))
            rp.append(np.repeat(e.gl, ne)); cp.append(np.tile(e.gl, ne)); vp.append(Ke.ravel())
    Kpl = (coo_matrix((np.concatenate(vp), (np.concatenate(rp), np.concatenate(cp))), shape=(ndof, ndof)).tocsr()
           if vp else coo_matrix((ndof, ndof)).tocsr())
    molas = getattr(m, "molas", None)                   # apoios elásticos, kN/m por gl
    if molas is not None:
        Kpl = (Kpl + coo_matrix((molas, (np.arange(ndof), np.arange(ndof))), shape=(ndof, ndof))).tocsr()
    # pontos das barras
    rcr = rho_cr(fct, aco.fyd, aco.Es / Ec)
    bb = np.array([b for s in segs for b in s.b]).reshape(-1, ne)
    wb = 1000.0 * np.array([s.barra.As * w for s in segs for w in s.w])
    glb = np.array([s.gl for s in segs for _ in s.b]).reshape(-1, ne)
    phib = np.array([s.barra.phi for s in segs for _ in s.b])
    rhob = np.array([s.barra.rho_ef if s.barra.rho_ef is not None else 0.0 for s in segs for _ in s.b])
    tcmb = rhob >= rcr
    tcmb &= np.array([s.barra.rho_ef is not None for s in segs for _ in s.b], bool)
    rhob = np.where(tcmb, rhob, 0.01)

    impostos = dict(deslocamento or {})
    gl_imp = np.array(sorted(impostos), int)
    sinal = np.array([math.copysign(1.0, impostos[g]) for g in gl_imp])
    fixos = np.array(sorted(set(m.fixos) | set(impostos)), int)
    livres = np.setdiff1d(np.arange(ndof), fixos)
    usados = np.zeros(ndof, bool)
    for e in elems:
        usados[e.gl] = True
    livres = livres[usados[livres]]
    u_fix = np.zeros(ndof)
    for g, v in m.fixos.items():
        u_fix[g] = v
    u_imp = np.zeros(ndof)
    for g, v in impostos.items():
        u_imp[g] = v
    F = m.cargas
    gen = carga_generalizada is not None
    Tq = None
    if gen:
        fg = np.asarray(carga_generalizada, float)[livres]
        cg = fg / np.abs(fg).sum()
        if placas_rigidas:
            # cada placa (gl em z dos nós do topo) se move como plano rígido, w = δ + a·(x − xp) + b·(y − yp), como
            # o deslocamento imposto uniforme do caso de um pilar (que converge em um passo de Newton); u_livres = T·q
            from scipy.sparse import csr_matrix as _csr
            pos = {int(g_): k for k, g_ in enumerate(livres)}
            escravos = {}
            for k, (gls, coefs) in enumerate(placas_rigidas):
                for g_, c_ in zip(gls, np.asarray(coefs, float)):
                    if int(g_) in pos:
                        escravos[pos[int(g_)]] = (k, c_)
            outros = [k for k in range(len(livres)) if k not in escravos]
            base = len(outros)
            li, co, va = list(outros), list(range(base)), [1.0] * base
            for k_l, (k, c_) in escravos.items():
                for j in range(3):
                    li.append(k_l); co.append(base + 3 * k + j); va.append(float(c_[j]))
            Tq = _csr((va, (li, co)), shape=(len(livres), base + 3 * len(placas_rigidas)))
    # padrão da matriz montado uma vez: a rigidez de cada ponto de Gauss soma no seu elemento e cada termo cai na
    # posição fixa do CSR (np.bincount), sem reordenar a matriz a cada iteração
    gle = glc[::npg]                                    # gl por elemento de concreto
    linhas = np.concatenate([np.repeat(gle, ne, axis=1).ravel(), np.repeat(glb, ne, axis=1).ravel()])
    colunas = np.concatenate([np.tile(gle, (1, ne)).ravel(), np.tile(glb, (1, ne)).ravel()])
    chaves, pos = np.unique(linhas.astype(np.int64) * ndof + colunas, return_inverse=True)
    cr, cc_ = np.divmod(chaves, ndof)
    indptr = np.searchsorted(cr, np.arange(ndof + 1))
    from scipy.sparse import csr_matrix
    BcT = Bc.transpose(0, 2, 1)

    def estado(u):
        fint = Kpl @ u
        kmin = 1.0
        vals = []
        if len(Bc):
            eps = np.einsum("nij,nj->ni", Bc, u[glc])
            sig, D, k = concreto_vet(eps, c, Ec)
            kmin = float(k.min())
            np.add.at(fint, glc, wc[:, None] * np.einsum("nji,nj->ni", Bc, sig))
            Kg = (wc[:, None, None] * BcT) @ D @ Bc
            vals.append(Kg.reshape(-1, npg, ne, ne).sum(axis=1).ravel())
        if len(bb):
            eb = np.einsum("nj,nj->n", bb, u[glb])
            sb = _tensao_barras_vet(eb, aco, fct, Ec, phib, rhob, tcmb)
            dlt = 1e-6                                  # módulo tangente da barra (Newton completo na armadura:
            Es_ = (_tensao_barras_vet(eb + dlt, aco, fct, Ec, phib, rhob, tcmb)   # com a secante, o encruamento
                   - _tensao_barras_vet(eb - dlt, aco, fct, Ec, phib, rhob, tcmb)) / (2 * dlt)   # não converge)
            Es_ = np.maximum(Es_, 1e-4 * aco.Es)
            np.add.at(fint, glb, (wb * sb)[:, None] * bb)
            Kb = (wb * Es_)[:, None, None] * (bb[:, :, None] * bb[:, None, :])
            vals.append(Kb.ravel())
        assert sum(len(v) for v in vals) == len(pos)    # os termos seguem o padrão montado
        dados = np.bincount(pos, weights=np.concatenate(vals), minlength=len(chaves)) if vals else np.zeros(0)
        K = Kpl + csr_matrix((dados, cc_, indptr), shape=(ndof, ndof))
        return K, fint, kmin

    def violacao(u) -> str:
        """Critério de parada do livro (3.6.7) violado no estado u ('' se nenhum)."""
        if len(Bc):
            ev = _principais(np.einsum("nij,nj->ni", Bc, u[glc]))
            if ev[:, -1].max() > EPS_PARADA_TRACAO:
                return f"deformação de tração do concreto acima de {EPS_PARADA_TRACAO:.0%}"
            if -ev[:, 0].min() > EPS_PARADA_COMPRESSAO:
                return f"deformação de compressão do concreto acima de {EPS_PARADA_COMPRESSAO:.0%}"
        if len(bb):
            sb = _tensao_barras_vet(np.einsum("nj,nj->n", bb, u[glb]), aco, fct, Ec, phib, rhob, tcmb)
            if np.abs(sb).max() >= aco.ftd * (1.0 - 1e-9):
                return "armadura na resistência ft na fissura"
        return ""

    def equilibrar(lam, u0):
        """Newton com a rigidez secante e busca linear por bisseção do passo (o resíduo tem de cair a cada
        iteração); sem queda depois de 8 bisseções, não há equilíbrio nesta carga."""
        u = u0.copy()
        u[fixos] = u_fix[fixos] + lam * u_imp[fixos]
        K, fint, kmin = estado(u)
        res = lam * F[livres] - fint[livres]
        ref = max(np.linalg.norm(lam * F[livres]), np.linalg.norm(fint[gl_imp]) if len(gl_imp) else 0.0, 1e-9)
        nr = np.linalg.norm(res)
        for _ in range(max_iter):
            if nr <= tol * ref:
                return u, kmin
            du = spsolve(K[livres][:, livres], res)
            if not np.all(np.isfinite(du)):
                return None, kmin
            alfa = 1.0
            for _ in range(9):
                ut = u.copy()
                ut[livres] += alfa * du
                Kt, ft, kt = estado(ut)
                rt = lam * F[livres] - ft[livres]
                nt = np.linalg.norm(rt)
                if nt < nr:
                    break
                alfa /= 2
            else:
                return None, kmin
            u, K, res, nr, kmin = ut, Kt, rt, nt, kt
            if np.max(np.abs(u)) > 1.0:                 # deslocamento de 1 m: mecanismo
                return None, kmin
        return None, kmin

    def equilibrar_gen(lam, u0, P0):
        """Newton orlado: P incógnita e c·u = lam·desloc_ref em todas as iterações (o preditor já leva o vínculo)."""
        u, P = u0.copy(), P0
        u[fixos] = u_fix[fixos]
        K, fint, kmin = estado(u)
        alvo = lam * desloc_ref
        red = (lambda x: x) if Tq is None else (lambda x: Tq.T @ x)     # para o espaço q (placas rígidas)
        fq, cq = red(fg), red(cg)
        for it in range(max_iter + 1):
            r = red(P * fg + lam * F[livres] - fint[livres])
            g = cg @ u[livres] - alvo
            nr = np.linalg.norm(r)
            if it > 0 and nr <= tol * max(np.linalg.norm(P * fq), 1e-9) and abs(g) <= tol * max(alvo, 1e-12):
                return u, P, kmin
            if it == max_iter:
                return None, P, kmin
            # uma fatoração para os dois lados direitos
            Kl = K[livres][:, livres]
            if Tq is not None:
                Kl = Tq.T @ Kl @ Tq
            sol = spsolve(Kl.tocsc(), np.column_stack([r, fq]))
            du1, v = sol[:, 0], sol[:, 1]
            cv = cq @ v
            if not (np.all(np.isfinite(du1)) and np.all(np.isfinite(v))) or abs(cv) < 1e-300:
                return None, P, kmin
            dP = (-g - cq @ du1) / cv
            du = du1 + dP * v
            if Tq is not None:
                du = Tq @ du
            alfa = 1.0
            for _ in range(9):
                ut = u.copy()
                ut[livres] += alfa * du
                Pt = P + alfa * dP
                Kt, ft, kt = estado(ut)
                # o vínculo é linear: com alfa < 1 ele fica de fora por (1 − alfa)·g, corrigido na iteração seguinte
                nt = np.linalg.norm(red(Pt * fg + lam * F[livres] - ft[livres]))
                if nt < nr or it == 0:
                    break
                alfa /= 2
            else:
                return None, P, kmin
            u, P, K, fint, kmin = ut, Pt, Kt, ft, kt
            if np.max(np.abs(u)) > 1.0:
                return None, P, kmin
        return None, P, kmin

    u = np.zeros(ndof)
    P = 0.0
    lam, dlam = 0.0, fator_max / passos
    hist = []
    estados = []
    curva = []
    kfin = 1.0
    pico, u_pico, lam_pico = 0.0, u, 0.0
    abaixo = 0                                          # passos seguidos abaixo de 85 % do pico
    motivo_parada = ""
    while dlam > precisao * max(lam, dlam) and lam < fator_max - 1e-12:
        if gen:
            tent, Pt, kmin = equilibrar_gen(min(lam + dlam, fator_max), u, P)
        else:
            tent, kmin = equilibrar(min(lam + dlam, fator_max), u)
        if tent is None:
            dlam /= 2
            continue
        if parada:
            v = violacao(tent)
            if v:
                motivo_parada = v
                dlam /= 2
                continue
        lam = min(lam + dlam, fator_max)
        u, kfin = tent, kmin
        hist.append(lam)
        if gen:
            P = Pt
        if guardar:
            estados.append((P if gen else lam, u))
        if len(gl_imp) or gen:
            reac = P if gen else float((sinal * estado(u)[1][gl_imp]).sum())
            curva.append((lam, reac))
            if reac > pico:
                pico, u_pico, lam_pico = reac, u, lam
            # conta só a queda que não se recupera: na fissuração a reação cai e volta a subir (com pouca armadura, a
            # queda do primeiro passo elástico passa de 15 % por vários passos); no colapso ela só desce
            subindo = len(curva) > 1 and reac > curva[-2][1]
            # carga generalizada (placa com força, não com deslocamento): o ramo descendente é suave (cai 1 % por
            # passo); a queda que conta é abaixo de 97 % do pico, sempre descendo (Q.5h5)
            queda = 0.97 if gen else 0.85
            abaixo = abaixo + 1 if reac < queda * pico and not subindo else 0
            if abaixo >= QUEDA_PASSOS:
                break
    if len(gl_imp) or gen:
        u = u_pico                                      # u, fator e tensões do pico; curva e hist até a parada
    sig_b = []
    for bar in m.barras:
        idx = np.array([k for k, s in enumerate(s_ for s_ in segs for _ in s_.b) if s.barra is bar], int)
        if len(idx):
            eb = np.einsum("nj,nj->n", bb[idx], u[glb[idx]])
            sig_b.append(float(_tensao_barras_vet(eb, aco, fct, Ec, phib[idx], rhob[idx], tcmb[idx]).max()))
        else:
            sig_b.append(0.0)
    motivo = "" if lam < fator_max - 1e-12 else "fator máximo atingido sem colapso"
    if len(gl_imp) or gen:
        motivo = ("pico da reação" if abaixo >= QUEDA_PASSOS else
                  motivo or "passo menor que a precisão sem queda da reação (falha de convergência)")
        lam = lam_pico
    if motivo_parada and abaixo < QUEDA_PASSOS and lam < fator_max - 1e-12:
        motivo = f"critério de parada (3.6.7): {motivo_parada}"
    return Resultado(lam, u, hist, sig_b, kfin, motivo, curva, pico, estados)
