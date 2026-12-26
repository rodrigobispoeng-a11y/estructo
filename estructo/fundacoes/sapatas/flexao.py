"""P.6i3d3: flexão e cortante da sapata de um pilar (isolada ou de divisa) sobre o contato rígido (P.6i3d1). Sem Qt;
kN, m, kPa (armaduras em m²).

Porta do motor do SapataCalc (`sapcalc/design.py` e `structure.dimensionar`, mesmo autor), no modelo rígido:
- forma: reta (h0 = h1) ou chanfrada; a espessura é t = h0 + (h1 − h0)·min(fx, fy), com fx e fy a fração do caminho
  da borda da base à plataforma (1 na plataforma, 0 na borda), o tronco de faces planas do modelo (P.6i3a);
- pressão de dimensionamento q − g: a reação do solo menos o peso próprio da mesma combinação, que não flete a placa
  apoiada no solo; g uniforme na reta e proporcional à espessura na chanfrada;
- classificação (NBR 6118:2023, 22.6.1): rígida quando h ≥ (2/3)·c, com c o maior balanço da face do pilar à borda (com
  o pilar fora do centro o maior balanço governa; SapataCalc);
- flexão pelo método das seções do CEB-70 (Bastos, 2019, 1.6.5): seção S1 a 0,15 do lado do pilar para dentro da face;
  o momento é o da reação líquida entre S1 e a borda (a carga do pilar não entra); d ≤ 1,5·c; validade h/2 ≤ c ≤ 2h;
  menor armadura ≥ 1/5 da maior. Bloco retangular (17.2.2) com σcd = αc·ηc·fcd, x/d ≤ 0,45 (≤ 0,35 acima de C50,
  14.6.4.3); As,mín pela taxa da Tabela 17.3 (CA-50, γc = 1,4, γs = 1,15) ou pelo Md,mín = 0,8·W0·fctk,sup
  (17.3.5.2.1) fora dela, com 0,15 % de mínimo, sobre a área real da seção;
- na chanfrada a compressão fica no topo da seção real (plataforma e rampas): o bloco de profundidade y comprime o
  concreto acima da cota h1 − y; se passa da plataforma, a tensão é 0,9·αc·ηc·fcd (17.2.2; SapataCalc);
- cortante numa direção (19.4.1, laje sem armadura transversal, bw = largura toda) na seção a d da face (ACI 318, como
  o SapataCalc; o CEB-70 usa d/2: divergência registrada no SapataCalc, E13); na sapata rígida não se aplica (a
  compressão diagonal é verificada no contorno C da punção, 22.6.2.2);
- d por camada: barras em x na camada externa, dx = h − c − Ø/2; barras em y sobre elas, dy = dx − Ø.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.concreto import ancoragem as anc
from estructo.fundacoes.sapatas import contato as ct
from estructo.normas import materiais_6118 as pm6118
from estructo.vigas import parametros as pm

ESPACAMENTO_MAX = 0.20          # m: 20.1 (s ≤ 2h e ≤ 20 cm)
DMAX_AGREGADO = 0.019           # m: brita 1 (18.3.2.2), o do SapataCalc
RHO_MIN_ABSOLUTO = 0.0015       # 17.3.5.2.1
FRACAO_S1 = 0.15                # CEB-70: S1 a 0,15 do lado do pilar para dentro da face
N_GRADE = 400                   # integração do peso na chanfrada (pontos médios por direção)


# --- materiais --------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Materiais:
    fck: float                  # MPa
    fyk: float                  # MPa
    gama_c: float = 1.4
    gama_s: float = 1.15

    @property
    def classe(self) -> float:  # MPa: o fck dos coeficientes (D-2431)
        return pm6118.fck_da_classe(self.fck)

    @property
    def fcd(self) -> float:     # kPa
        return self.fck / self.gama_c * 1000.0

    @property
    def fyd(self) -> float:     # kPa
        return self.fyk / self.gama_s * 1000.0

    @property
    def lam(self) -> float:     # 17.2.2
        return 0.8 if self.classe <= 50 else 0.8 - (self.classe - 50) / 400

    @property
    def sigma_cd(self) -> float:
        """αc·ηc·fcd (kPa), 17.2.2 e 8.2.10.1 (ηc = (40/fck)^(1/3) acima de 40 MPa)."""
        fck = self.classe
        ac = 0.85 if fck <= 50 else 0.85 * (1 - (fck - 50) / 200)
        eta = 1.0 if fck <= 40 else (40 / fck) ** (1 / 3)
        return ac * eta * self.fcd

    @property
    def xd_lim(self) -> float:  # 14.6.4.3
        return 0.45 if self.classe <= 50 else 0.35

    @property
    def fctm(self) -> float:    # MPa, 8.2.5
        return anc.fctm(self.fck)

    def fctd(self, fck_max: float | None = None) -> float:
        """fctk,inf/γc = 0,7·fctm/γc (MPa), 8.2.5; `fck_max` limita o fck (19.4.1: até 60 MPa)."""
        fck = self.fck if fck_max is None else min(self.fck, fck_max)
        return anc.fctd(fck, self.gama_c)

    def rho_min(self, d_h: float = 0.8) -> float:
        """Taxa mínima de flexão (As/Ac): Tabela 17.3 no domínio dela (CA-50, γc = 1,4, γs = 1,15); fora, pelo
        Md,mín = 0,8·W0·fctk,sup (17.3.5.2.1) na seção retangular com d = 0,8·h, com 0,15 % de mínimo."""
        if abs(self.fyk - 500) < 1e-6 and abs(self.gama_c - 1.4) < 1e-9 and abs(self.gama_s - 1.15) < 1e-9:
            return pm.rho_min_tabela(self.fck)
        m = 0.8 / 6 * 1.3 * self.fctm * 1000          # Md,mín/(b·h²), kPa
        lx = d_h - math.sqrt(d_h * d_h - 2 * m / self.sigma_cd)
        return max(m / (self.fyd * (d_h - lx / 2)), RHO_MIN_ABSOLUTO)


# --- forma ------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Forma:
    """Base B × L com origem no centro; plataforma (x0, x1, y0, y1) no mesmo sistema (a base inteira na reta)."""
    B: float
    L: float
    h1: float
    h0: float
    plataforma: tuple[float, float, float, float]

    @property
    def reta(self) -> bool:
        return self.h1 - self.h0 < 1e-9

    @staticmethod
    def _frac(v, a0, a1, meia):
        v = np.asarray(v, dtype=float)
        fe = np.clip((v + meia) / max(a0 + meia, 1e-12), 0.0, 1.0) if a0 > -meia + 1e-12 else np.ones_like(v)
        fd = np.clip((meia - v) / max(meia - a1, 1e-12), 0.0, 1.0) if a1 < meia - 1e-12 else np.ones_like(v)
        return np.where(v < a0, fe, np.where(v > a1, fd, 1.0))

    def espessura(self, x, y):
        if self.reta:
            return np.full(np.broadcast(np.asarray(x), np.asarray(y)).shape, self.h1)
        x0, x1, y0, y1 = self.plataforma
        fx = self._frac(x, x0, x1, self.B / 2)
        fy = self._frac(y, y0, y1, self.L / 2)
        return self.h0 + (self.h1 - self.h0) * np.minimum(fx, fy)

    @property
    def volume(self) -> float:
        x0, x1, y0, y1 = self.plataforma
        bt, lt = x1 - x0, y1 - y0
        H = self.h1 - self.h0
        return self.B * self.L * self.h0 + H / 6 * (self.B * self.L + bt * lt + (self.B + bt) * (self.L + lt))

    def perfil(self, eixo: int, s: float, n: int = 2001):
        """(u, t): a espessura ao longo do corte s, perpendicular a x (eixo 0) ou a y (eixo 1)."""
        meia = (self.L, self.B)[eixo] / 2
        u = np.linspace(-meia, meia, n)
        t = self.espessura(np.full(n, s), u) if eixo == 0 else self.espessura(u, np.full(n, s))
        return u, t

    def area_secao(self, eixo: int, s: float) -> float:
        u, t = self.perfil(eixo, s)
        return float(np.trapezoid(t, u))


# --- esforços nas seções ----------------------------------------------------------------------------------------------
def _retangulo(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _reacao(contato: ct.Contato, x0, x1, y0, y1):
    """(∫q, ∫q·x, ∫q·y) no retângulo (exato: q afim no polígono em contato recortado)."""
    poli = list(contato.poligono)
    for coef in ((-x0, 1.0, 0.0), (x1, -1.0, 0.0), (-y0, 0.0, 1.0), (y1, 0.0, -1.0)):
        if len(poli) < 3:
            return 0.0, 0.0, 0.0
        poli = ct.recortar(poli, coef)
    if len(poli) < 3:
        return 0.0, 0.0, 0.0
    A, Sx, Sy, Sxx, Sxy, Syy = ct.momentos(poli)
    a, b, c = contato.a, contato.b, contato.c
    return a * A + b * Sx + c * Sy, a * Sx + b * Sxx + c * Sxy, a * Sy + b * Sxy + c * Syy


def _peso(forma: Forma, P: float, x0, x1, y0, y1):
    """(∫g, ∫g·x, ∫g·y) do peso próprio P (kN) no retângulo: uniforme na reta (exato), proporcional à espessura na
    chanfrada (pontos médios numa grade de N_GRADE × N_GRADE)."""
    if P == 0 or x1 <= x0 or y1 <= y0:
        return 0.0, 0.0, 0.0
    if forma.reta:
        g = P / (forma.B * forma.L)
        A = (x1 - x0) * (y1 - y0)
        return g * A, g * A * (x0 + x1) / 2, g * A * (y0 + y1) / 2
    xs = x0 + (np.arange(N_GRADE) + 0.5) * (x1 - x0) / N_GRADE
    ys = y0 + (np.arange(N_GRADE) + 0.5) * (y1 - y0) / N_GRADE
    X, Y = np.meshgrid(xs, ys)
    w = forma.espessura(X, Y) * (P / forma.volume) * ((x1 - x0) * (y1 - y0) / N_GRADE ** 2)
    return float(w.sum()), float((w * X).sum()), float((w * Y).sum())


def esforcos_no_corte(forma: Forma, contato: ct.Contato, P: float, eixo: int, s: float, lado: int):
    """(V, M) no corte s (perpendicular a x no eixo 0, a y no eixo 1) pela parte do lado `lado` (+1: coordenadas
    maiores que s): a reação líquida q − g dessa parte e o momento dela em relação ao corte (positivo: tração
    embaixo). A carga do pilar não entra (cortes fora do pilar ou a seção S1 do CEB-70)."""
    B, L = forma.B, forma.L
    if eixo == 0:
        reg = (s, B / 2, -L / 2, L / 2) if lado > 0 else (-B / 2, s, -L / 2, L / 2)
        k = 1
    else:
        reg = (-B / 2, B / 2, s, L / 2) if lado > 0 else (-B / 2, B / 2, -L / 2, s)
        k = 2
    r = _reacao(contato, *reg)
    g = _peso(forma, P, *reg)
    F = r[0] - g[0]
    Fm = r[k] - g[k]
    M = Fm - s * F if lado > 0 else s * F - Fm
    return F, M


# --- flexão -----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Armadura:
    Md: float                   # kN·m
    As: float | None            # m², calculada (None: o concreto não resiste com armadura simples)
    As_min: float               # m²
    x_d: float | None
    ok: bool                    # x/d dentro do limite
    b_c: float | None = None    # m, largura média comprimida (seção real)

    @property
    def requerida(self) -> float | None:
        return None if self.As is None else max(self.As, self.As_min)


def armadura_retangular(Md: float, b: float, d: float, h: float, mat: Materiais) -> Armadura:
    """Flexão simples na seção b × h (17.2.2): λx = d − √(d² − 2·Md/(σcd·b)), As = Md/(fyd·(d − λx/2))."""
    as_min = mat.rho_min() * b * h
    if Md <= 1e-9:
        return Armadura(0.0, 0.0, as_min, 0.0, True)
    disc = d * d - 2 * Md / (mat.sigma_cd * b)
    if disc < 0:
        return Armadura(Md, None, as_min, None, False)
    lx = d - math.sqrt(disc)
    x_d = lx / mat.lam / d
    return Armadura(Md, Md / (mat.fyd * (d - lx / 2)), as_min, x_d, x_d <= mat.xd_lim + 1e-12)


def armadura_secao_real(Md: float, u, t, d: float, mat: Materiais, n: int = 60) -> Armadura:
    """Flexão com compressão no topo da seção real de espessura t(u) e fundo plano (d medido do topo, h = máx t),
    como o `armadura_flexao_secao` do SapataCalc: o bloco de profundidade y comprime o concreto acima da cota h − y,
    com σ = σcd enquanto fica na plataforma e 0,9·σcd quando a largura diminui para o topo (17.2.2). As,mín pela área
    real da seção."""
    u, t = np.asarray(u, dtype=float), np.asarray(t, dtype=float)
    h = float(t.max())
    area = float(np.trapezoid(t, u))
    as_min = mat.rho_min() * area
    if Md <= 1e-9:
        return Armadura(0.0, 0.0, as_min, 0.0, True, 0.0)
    b_topo = float(np.trapezoid((t >= h - 1e-9).astype(float), u))
    du = np.diff(u)
    w = np.zeros_like(u)
    w[:-1] += du / 2
    w[1:] += du / 2

    def resultante(y):
        c = np.maximum(t - (h - y), 0.0)
        A = float(c @ w)
        if A <= 1e-12:
            return 0.0, 0.0, 0.0
        zc = float((c * (2 * y - c)) @ w) / 2 / A        # profundidade do centroide abaixo do topo
        sig = mat.sigma_cd * (0.9 if A > b_topo * y * (1 + 1e-6) else 1.0)
        return sig * A, zc, A

    ys = np.linspace(0.0, d, 201)
    ms = [resultante(y)[0] * (d - resultante(y)[1]) for y in ys]
    k = int(np.argmax(ms))
    if Md > ms[k]:
        return Armadura(Md, None, as_min, None, False, None)
    lo, hi = 0.0, float(ys[k])
    for _ in range(n):
        y = (lo + hi) / 2
        R, zc, _A = resultante(y)
        lo, hi = (y, hi) if R * (d - zc) < Md else (lo, y)
    y = (lo + hi) / 2
    R, zc, A = resultante(y)
    x_d = y / mat.lam / d
    return Armadura(Md, R / mat.fyd, as_min, x_d, x_d <= mat.xd_lim + 1e-12, A / y)


@dataclass(frozen=True)
class Arranjo:
    n: int
    phi: float                  # mm
    s: float                    # m
    As: float                   # m²
    ok: bool                    # espaçamento livre ≥ mínimo
    s_max: float


def area_barra(phi_mm: float) -> float:
    return math.pi * (phi_mm / 1000) ** 2 / 4


def arranjo(As: float, largura: float, h: float, cobrimento: float, phi_mm: float) -> Arranjo:
    """Barras de Ø fixo na largura: n ≥ 2, n ≥ As/Ab e espaçamento ≤ mín(2h, 20 cm) (20.1); livre ≥ máx(2 cm, Ø,
    1,2·dmáx) (18.3.2.2)."""
    ab = area_barra(phi_mm)
    util = max(largura - 2 * cobrimento - phi_mm / 1000, 1e-3)
    smax = min(ESPACAMENTO_MAX, 2 * h)
    n = max(2, math.ceil(As / ab - 1e-9), math.ceil(util / smax - 1e-9) + 1)
    s = util / (n - 1)
    livre = max(0.02, phi_mm / 1000, 1.2 * DMAX_AGREGADO)
    return Arranjo(n, phi_mm, s, n * ab, s - phi_mm / 1000 >= livre - 1e-9, smax)


# --- cortante ---------------------------------------------------------------------------------------------------------
def cortante_laje(bw: float, d: float, rho1: float, mat: Materiais) -> float:
    """VRd1 (kN), 19.4.1 sem protensão: τRd = 0,25·fctd (fck limitado a 60 MPa), k = |1,6 − d| ≥ 1 (armadura
    inferior de face a face), VRd1 = τRd·k·(1,2 + 40·ρ1)·bw·d, ρ1 ≤ 0,02."""
    trd = 0.25 * mat.fctd(60.0) * 1000
    k = max(1.0, 1.6 - d)
    return trd * k * (1.2 + 40 * min(rho1, 0.02)) * bw * d


# --- a sapata de um pilar ---------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class SecaoFlexao:
    eixo: str                   # "x" (barras em x) ou "y"
    s: float                    # m, posição de S1
    balanco: float              # m, da face do pilar à borda do lado de S1
    d: float                    # m, efetivo (≤ 1,5·c)
    M: float                    # kN·m
    armadura: Armadura
    requerida: float | None     # m², depois da regra de 1/5
    arranjo: Arranjo | None
    valida: bool                # h/2 ≤ c ≤ 2h (CEB-70)


@dataclass(frozen=True)
class SecaoCortante:
    eixo: str
    s: float
    V: float
    bw: float
    d: float
    rho1: float
    VRd1: float

    @property
    def atende(self) -> bool:
        return self.V <= self.VRd1 + 1e-9


@dataclass(frozen=True)
class ResultadoFlexao:
    rigida: bool
    balancos: tuple[float, float]   # maior balanço em x e em y
    secoes: tuple[SecaoFlexao, ...]
    cortes: tuple[SecaoCortante, ...]   # vazio na rígida
    avisos: tuple[str, ...]

    @property
    def flexao_atende(self) -> bool | None:
        if not all(s.valida for s in self.secoes):
            return None                 # fora do domínio do CEB-70: não verificado
        return all(s.armadura.As is not None and s.armadura.ok and s.arranjo is not None and s.arranjo.ok
                   for s in self.secoes)

    @property
    def cortante_atende(self) -> bool | None:
        return None if self.rigida else all(c.atende for c in self.cortes)


def regra_um_quinto(reqs):
    """CEB-70: a menor armadura é no mínimo 1/5 da maior (sem efeito se alguma falta)."""
    if any(r is None for r in reqs):
        return list(reqs)
    maior = max(reqs)
    return [max(r, maior / 5) for r in reqs]


def classificar(forma: Forma, pilar: tuple[float, float, float, float]) -> tuple[bool, float, float]:
    """(rígida, cx, cy): maior balanço da face do pilar à borda em cada direção; rígida se h1 ≥ (2/3)·c nas duas
    (22.6.1)."""
    x0, x1, y0, y1 = pilar
    cx = max(forma.B / 2 - x1, x0 + forma.B / 2, 0.0)
    cy = max(forma.L / 2 - y1, y0 + forma.L / 2, 0.0)
    return forma.h1 >= 2 * max(cx, cy) / 3 - 1e-12, cx, cy


def dimensionar(forma: Forma, pilar: tuple[float, float, float, float], contato: ct.Contato, peso_proprio: float,
                mat: Materiais, cobrimento: float, phi_mm: float) -> ResultadoFlexao:
    """Flexão (CEB-70) e cortante da sapata de um pilar numa combinação de cálculo. `pilar` é a caixa (x0, x1, y0, y1)
    do pilar no sistema do centro da base; `contato` o da combinação (com o peso próprio na resultante) e
    `peso_proprio` o peso já com o fator da combinação, que se desconta da reação."""
    rigida, cx, cy = classificar(forma, pilar)
    h, B, L = forma.h1, forma.B, forma.L
    dl = (h - cobrimento - phi_mm / 1000 * 0.5, h - cobrimento - phi_mm / 1000 * 1.5)
    larg = (L, B)
    avisos = []
    brutas = []
    for eixo in (0, 1):
        a0, a1 = (pilar[0], pilar[1]) if eixo == 0 else (pilar[2], pilar[3])
        meia = (B, L)[eixo] / 2
        dim = a1 - a0
        candidatos = []
        for lado, face, c in ((1, a1, meia - a1), (-1, a0, a0 + meia)):
            s = face - lado * FRACAO_S1 * dim
            _V, M = esforcos_no_corte(forma, contato, peso_proprio, eixo, s, lado)
            candidatos.append((M, c, s))
        M, c, s = max(candidatos, key=lambda t: t[0])
        valida = h / 2 - 1e-9 <= c <= 2 * h + 1e-9
        if not valida:
            avisos.append(f"balanço c = {c:.3f} m fora de h/2 ≤ c ≤ 2h (CEB-70) na direção {'xy'[eixo]}"
                          + ("; trata-se de bloco" if c < h / 2 else ""))
        d_ef = min(dl[eixo], 1.5 * c) if c > 0 else dl[eixo]
        if forma.reta:
            arm = armadura_retangular(max(M, 0.0), larg[eixo], d_ef, h, mat)
        else:
            arm = armadura_secao_real(max(M, 0.0), *forma.perfil(eixo, s), d_ef, mat)
        brutas.append((eixo, s, c, d_ef, M, arm, valida))
    reqs = regra_um_quinto([b[5].requerida for b in brutas])
    secoes = []
    for (eixo, s, c, d_ef, M, arm, valida), req in zip(brutas, reqs):
        if req is not None and arm.requerida is not None and req > arm.requerida + 1e-15:
            avisos.append(f"armadura em {'xy'[eixo]} elevada a 1/5 da maior (CEB-70)")
        arr = arranjo(req, larg[eixo], forma.h0, cobrimento, phi_mm) if req is not None else None
        secoes.append(SecaoFlexao("xy"[eixo], s, c, d_ef, M, arm, req, arr, valida))
    cortes = []
    if not rigida:      # SapataCalc: na flexível a tração não é uniforme na largura (concentração junto ao pilar)
        avisos.append("sapata flexível: concentração da flexão junto ao pilar não verificada")
        for eixo in (0, 1):
            a0, a1 = (pilar[0], pilar[1]) if eixo == 0 else (pilar[2], pilar[3])
            meia = (B, L)[eixo] / 2
            bw = larg[eixo]
            arr = secoes[eixo].arranjo
            for lado, face in ((1, a1), (-1, a0)):
                s = face + lado * dl[eixo]
                if not -meia < s < meia:
                    continue
                V, _M = esforcos_no_corte(forma, contato, peso_proprio, eixo, s, lado)
                if forma.reta:
                    ds = dl[eixo]
                else:   # d da seção retangular de mesma área no corte, na camada da direção (SapataCalc)
                    ds = forma.area_secao(eixo, s) / bw - cobrimento - phi_mm / 1000 * (0.5 if eixo == 0 else 1.5)
                rho1 = arr.As / (bw * ds) if arr is not None else 0.0
                cortes.append(SecaoCortante("xy"[eixo], s, abs(V), bw, ds, rho1, cortante_laje(bw, ds, rho1, mat)))
    return ResultadoFlexao(rigida, (cx, cy), tuple(secoes), tuple(cortes), tuple(avisos))


# --- a sapata do modelo -----------------------------------------------------------------------------------------------
def forma_e_pilar(edificio, pavimento_id: str, sapata):
    """(`Forma`, caixa do pilar) da sapata lançada de um pilar, no sistema do centro da base (eixos locais da sapata).
    A associada fica para o P.6i3d3b (ValueError)."""
    from estructo.modelo import sapatas as sm
    if len(sapata.pilares) != 1:
        raise ValueError(f"{sapata.nome}: flexão da associada ainda não disponível (P.6i3d3b)")
    if not sm.retangular(sapata):
        raise ValueError(f"a base da sapata {sapata.nome} não é um retângulo nos eixos locais")
    b0, b1, c0, c1 = sm._caixa(sapata.contorno)
    uc, vc = (b0 + b1) / 2, (c0 + c1) / 2
    plat = sm.plataforma(edificio, pavimento_id, sapata) or (b0, b1, c0, c1)
    forma = Forma(b1 - b0, c1 - c0, float(sapata.altura), float(sapata.altura_borda),
                  (plat[0] - uc, plat[1] - uc, plat[2] - vc, plat[3] - vc))
    _pilares, locais = sm.secoes_no_sistema_da_sapata(edificio, pavimento_id, sapata)
    xs = [x - uc for x, _y in locais[0]]
    ys = [y - vc for _x, y in locais[0]]
    return forma, (min(xs), max(xs), min(ys), max(ys))
