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
(divergência = colapso, 3.6.7).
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


def calcular(m: Modelo, passos: int = 20, tol: float = 1e-4, max_iter: int = 100, fator_max: float = 10.0,
             precisao: float = 0.002, deslocamento: dict[int, float] | None = None) -> Resultado:
    """Fator de carga último por controle de carga (3.6.7): sobe o fator em passos; um passo que não equilibra é
    dividido ao meio; para quando o passo fica menor que `precisao` (relativo ao último fator equilibrado). Cada passo
    é resolvido pelo método de Newton com a rigidez secante (3.6.5).

    Com `deslocamento` (gl → deslocamento de referência, m), o controle passa a ser por deslocamento imposto: o fator
    multiplica esses deslocamentos (as cargas de `m.cargas` ficam fixas, normalmente zero) e o resultado traz a curva
    reação × fator e a reação máxima (`reacao_max`, kN, soma das reações nos gl impostos, no sentido do deslocamento).
    Separa o colapso (a reação cai depois do pico) da falha de convergência do controle de carga. Para quando a reação
    cai abaixo de 85 % do pico por QUEDA_PASSOS passos seguidos (a queda da
    primeira fissuração se recupera) ou o passo fica menor que `precisao`."""
    elems, segs = _montar(m)
    ndof = 2 * m.n_nos
    c, aco = m.concreto, m.aco
    Ec, fct = c.E, c.fct
    # pontos de Gauss do concreto
    con = [e for e in elems if not e.placa]
    Bc = np.array([B for e in con for B in e.Bs]).reshape(-1, 3, 8)
    wc = 1000.0 * np.array([w for e in con for w in e.w])          # MPa·m³ → kN·m
    glc = np.repeat(np.array([e.gl for e in con]).reshape(-1, 8), 4, axis=0)
    # placas elásticas (ν = 0,3): rigidez constante
    nu = 0.3
    Dpl = m.E_placa / (1 - nu * nu) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    rp, cp, vp = [], [], []
    for e in elems:
        if e.placa:
            Ke = sum(1000.0 * w * (B.T @ Dpl @ B) for B, w in zip(e.Bs, e.w))
            rp.append(np.repeat(e.gl, 8)); cp.append(np.tile(e.gl, 8)); vp.append(Ke.ravel())
    Kpl = (coo_matrix((np.concatenate(vp), (np.concatenate(rp), np.concatenate(cp))), shape=(ndof, ndof)).tocsr()
           if vp else coo_matrix((ndof, ndof)).tocsr())
    # pontos das barras
    rcr = rho_cr(fct, aco.fyd, aco.Es / Ec)
    bb = np.array([b for s in segs for b in s.b]).reshape(-1, 8)
    wb = 1000.0 * np.array([s.barra.As * w for s in segs for w in s.w])
    glb = np.array([s.gl for s in segs for _ in s.b]).reshape(-1, 8)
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
    rc = np.repeat(glc, 8, axis=1).ravel()
    cc = np.tile(glc, (1, 8)).ravel()
    rb = np.repeat(glb, 8, axis=1).ravel()
    cb = np.tile(glb, (1, 8)).ravel()

    def estado(u):
        fint = Kpl @ u
        kmin = 1.0
        vals, rows, cols = [], [], []
        if len(Bc):
            eps = np.einsum("nij,nj->ni", Bc, u[glc])
            sig, D, k = _concreto_vet(eps, c, Ec)
            kmin = float(k.min())
            np.add.at(fint, glc, wc[:, None] * np.einsum("nji,nj->ni", Bc, sig))
            Kg = wc[:, None, None] * np.einsum("nji,njk,nkl->nil", Bc, D, Bc)
            vals.append(Kg.ravel()); rows.append(rc); cols.append(cc)
        if len(bb):
            eb = np.einsum("nj,nj->n", bb, u[glb])
            sb = _tensao_barras_vet(eb, aco, fct, Ec, phib, rhob, tcmb)
            dlt = 1e-6                                  # módulo tangente da barra (Newton completo na armadura:
            Es_ = (_tensao_barras_vet(eb + dlt, aco, fct, Ec, phib, rhob, tcmb)   # com a secante, o encruamento
                   - _tensao_barras_vet(eb - dlt, aco, fct, Ec, phib, rhob, tcmb)) / (2 * dlt)   # não converge)
            Es_ = np.maximum(Es_, 1e-4 * aco.Es)
            np.add.at(fint, glb, (wb * sb)[:, None] * bb)
            Kb = (wb * Es_)[:, None, None] * np.einsum("ni,nj->nij", bb, bb)
            vals.append(Kb.ravel()); rows.append(rb); cols.append(cb)
        K = Kpl + coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                             shape=(ndof, ndof)).tocsr()
        return K, fint, kmin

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

    u = np.zeros(ndof)
    lam, dlam = 0.0, fator_max / passos
    hist = []
    curva = []
    kfin = 1.0
    pico, u_pico, lam_pico = 0.0, u, 0.0
    abaixo = 0                                          # passos seguidos abaixo de 85 % do pico
    while dlam > precisao * max(lam, dlam) and lam < fator_max - 1e-12:
        tent, kmin = equilibrar(min(lam + dlam, fator_max), u)
        if tent is None:
            dlam /= 2
            continue
        lam = min(lam + dlam, fator_max)
        u, kfin = tent, kmin
        hist.append(lam)
        if len(gl_imp):
            reac = float((sinal * estado(u)[1][gl_imp]).sum())
            curva.append((lam, reac))
            if reac > pico:
                pico, u_pico, lam_pico = reac, u, lam
            abaixo = abaixo + 1 if reac < 0.85 * pico else 0
            if abaixo >= QUEDA_PASSOS:                  # a queda da fissuração se recupera; o colapso não
                break
    if len(gl_imp):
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
    if len(gl_imp):
        motivo = ("pico da reação" if abaixo >= QUEDA_PASSOS else
                  motivo or "passo menor que a precisão sem queda da reação (falha de convergência)")
        lam = lam_pico
    return Resultado(lam, u, hist, sig_b, kfin, motivo, curva, pico)
