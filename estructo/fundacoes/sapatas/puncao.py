"""P.6i3d4: punção da sapata de um pilar retangular alinhado (isolada ou de divisa), sobre o contato rígido. Sem Qt;
kN, m, kPa.

Porta do motor do SapataCalc (`sapcalc/design.py`: `puncao`, `puncao_borda`, `perimetro`; `structure.dimensionar`,
mesmo autor), NBR 6118:2023:
- contorno C (face do pilar, 19.5.3.1): τSd ≤ τRd2 = 0,27·αv2·fcd, αv2 = 1 − fck/250; trechos sobre a borda da base
  (pilar de divisa) não contam;
- contorno C′ a 2d (19.5.2.1, 19.5.3.2), só na sapata flexível (na rígida a punção não ocorre e vale só a compressão
  diagonal em C, 22.6.2.2): τRd1 = 0,13·(1 + √(20/d))·(100·ρ·fck)^(1/3), d em cm, 1 + √(20/d) ≤ 2, ρ ≤ 0,02;
- FSd = N − a reação líquida (q − g) dentro do contorno (19.5.2.1);
- τSd = FSd/(u·d) + K·MSd/(Wp·d) por direção (19.5.2.2), K da Tabela 19.2 com C1 paralelo à excentricidade,
  Wp = ∫|e| dℓ no contorno;
- pilar com a face na borda da base (19.5.2.3 borda; 19.5.2.4 canto): u* com os trechos perpendiculares à borda
  limitados a mín(1,5d; 0,5·C1) da face interna, MSd1 = MSd − FSd·e* ≥ 0 (e*: excentricidade do centroide de u*),
  K1 com C1/C2 e, na borda, o termo do momento paralelo com K2 de C2/(2·C1); no canto, cada borda em separado;
- C′ cortado por uma borda que não toca o pilar: só o trecho dentro da sapata (critério do SapataCalc, como o C″ de
  19.5.3.4; decisão do autor registrada lá); bordas opostas ou C′ cortado com o pilar em outra borda: não verificado;
- d médio das duas camadas (h − c − Ø); na chanfrada, o menor d nos quatro pontos do contorno sobre os eixos do pilar.
Os arcos dos cantos do contorno a 2d são aproximados por cordas, 16 por quarto de volta (o SapataCalc usa 16 no
pilar interno e 64 no de borda; a diferença é da ordem de 4·10⁻⁴).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.sapatas import contato as ct
from estructo.fundacoes.sapatas import flexao as fx

TABELA_K = ((0.5, 0.45), (1.0, 0.60), (2.0, 0.70), (3.0, 0.80))    # NBR 6118:2023, Tabela 19.2 (C1/C2, K)
TOL_BORDA = 1e-3                 # m: face do pilar a menos disso da borda conta como "na borda"
PASSOS = 16                      # cordas por quarto de volta nos cantos do contorno


def coef_k(razao: float) -> float:
    if razao <= TABELA_K[0][0]:
        return TABELA_K[0][1]
    for (r0, k0), (r1, k1) in zip(TABELA_K, TABELA_K[1:]):
        if razao <= r1:
            return k0 + (k1 - k0) * (razao - r0) / (r1 - r0)
    return TABELA_K[-1][1]


def tau_rd1(d: float, rho: float, mat: fx.Materiais) -> float:
    return 0.13 * min(2.0, 1 + math.sqrt(20 / (d * 100))) * (100 * min(rho, 0.02) * mat.fck) ** (1 / 3) * 1000


def tau_rd2(mat: fx.Materiais) -> float:
    return 0.27 * (1 - mat.fck / 250) * mat.fcd


# --- geometria do contorno --------------------------------------------------------------------------------------------
def caixa_em_poligono(caixa):
    x0, x1, y0, y1 = caixa
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def offset_convexo(poligono, r: float, passos: int = PASSOS):
    """Polígono convexo anti-horário afastado r (soma de Minkowski com o círculo): arestas transladadas e arcos nos
    vértices, `passos` cordas por quarto de volta."""
    if r <= 1e-12:
        return list(poligono)
    n = len(poligono)
    pts = []
    for i, (vx, vy) in enumerate(poligono):
        ax, ay = poligono[i - 1]
        bx, by = poligono[(i + 1) % n]
        a0 = math.atan2(-(vx - ax), vy - ay)
        a1 = math.atan2(-(bx - vx), by - vy)
        da = (a1 - a0) % (2 * math.pi)
        k = max(1, math.ceil(da / (math.pi / 2) * passos - 1e-9))
        for j in range(k + 1):
            t = a0 + da * j / k
            pts.append((vx + r * math.cos(t), vy + r * math.sin(t)))
    return pts


def _na_borda(a, b, B, L) -> bool:
    for i, lim in ((0, B / 2), (1, L / 2)):
        if abs(abs(a[i]) - lim) < 1e-7 and abs(abs(b[i]) - lim) < 1e-7 and abs(a[i] - b[i]) < 1e-7:
            return True
    return False


def _recorte_segmento(a, b, B, L):
    """Trecho do segmento dentro da base (Liang e Barsky)."""
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for pp, qq in ((-dx, a[0] + B / 2), (dx, B / 2 - a[0]), (-dy, a[1] + L / 2), (dy, L / 2 - a[1])):
        if abs(pp) < 1e-12:
            if qq < -1e-12:
                return None
            continue
        t = qq / pp
        if pp < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    if t1 <= t0 + 1e-12:
        return None
    return (a[0] + t0 * dx, a[1] + t0 * dy), (a[0] + t1 * dx, a[1] + t1 * dy)


def _int_abs(e0, e1, comp):
    """∫|e| dℓ num segmento em que e varia linearmente de e0 a e1."""
    if e0 * e1 >= 0:
        return abs(e0 + e1) / 2 * comp
    t = e0 / (e0 - e1)
    return (abs(e0) * t + abs(e1) * (1 - t)) / 2 * comp


def _segmentos(poligono, B, L, semiplanos=()):
    """Trechos do contorno dentro da base, fora da borda dela e nos semiplanos (eixo, sinal, c): sinal·coord ≤ c."""
    for a, b in zip(poligono, poligono[1:] + poligono[:1]):
        seg = _recorte_segmento(a, b, B, L)
        if seg is None or _na_borda(seg[0], seg[1], B, L):
            continue
        for eixo, sinal, c in semiplanos:
            fa, fb = sinal * seg[0][eixo] - c, sinal * seg[1][eixo] - c
            if fa > 1e-12 and fb > 1e-12:
                seg = None
                break
            if not (fa <= 1e-12 and fb <= 1e-12):
                t = fa / (fa - fb)
                m = (seg[0][0] + t * (seg[1][0] - seg[0][0]), seg[0][1] + t * (seg[1][1] - seg[0][1]))
                seg = (seg[0], m) if fa <= 1e-12 else (m, seg[1])
        if seg is None:
            continue
        comp = math.hypot(seg[1][0] - seg[0][0], seg[1][1] - seg[0][1])
        if comp > 1e-9:
            yield seg[0], seg[1], comp


def perimetro(poligono, centro, B, L):
    """(u, Wpx, Wpy): comprimento do contorno dentro da base (sem os trechos sobre a borda) e Wp = ∫|x − xc| dℓ (para
    My) e ∫|y − yc| dℓ (para Mx), 19.5.2.2."""
    u = wx = wy = 0.0
    for a, b, comp in _segmentos(poligono, B, L):
        u += comp
        wx += _int_abs(a[0] - centro[0], b[0] - centro[0], comp)
        wy += _int_abs(a[1] - centro[1], b[1] - centro[1], comp)
    return u, wx, wy


def reacao_no_poligono(forma: fx.Forma, contato: ct.Contato, P: float, convexo) -> float:
    """∫(q − g) dA dentro do polígono convexo anti-horário, limitado à base: q exato (polígono em contato recortado
    pelos lados), g do peso P uniforme na reta (área exata) e proporcional à espessura na chanfrada (grade)."""
    def recortado(poli):
        for (px, py), (qx, qy) in zip(convexo, convexo[1:] + convexo[:1]):
            if len(poli) < 3:
                return []
            b, c = -(qy - py), qx - px
            poli = ct.recortar(poli, (-(b * px + c * py), b, c))
        return poli
    ativo = recortado(list(contato.poligono))
    q = 0.0
    if len(ativo) >= 3:
        A, Sx, Sy, *_ = ct.momentos(ativo)
        q = contato.a * A + contato.b * Sx + contato.c * Sy
    if P == 0:
        return q
    B, L = forma.B, forma.L
    if forma.reta:
        base = recortado(caixa_em_poligono((-B / 2, B / 2, -L / 2, L / 2)))
        return q - (P / (B * L) * ct.momentos(base)[0] if len(base) >= 3 else 0.0)
    xs = [p[0] for p in convexo]
    ys = [p[1] for p in convexo]
    x0, x1 = max(min(xs), -B / 2), min(max(xs), B / 2)
    y0, y1 = max(min(ys), -L / 2), min(max(ys), L / 2)
    if x1 <= x0 or y1 <= y0:
        return q
    n = fx.N_GRADE
    X, Y = np.meshgrid(x0 + (np.arange(n) + 0.5) * (x1 - x0) / n, y0 + (np.arange(n) + 0.5) * (y1 - y0) / n)
    dentro = np.ones_like(X, dtype=bool)
    for (px, py), (qx, qy) in zip(convexo, convexo[1:] + convexo[:1]):
        dentro &= (qx - px) * (Y - py) - (qy - py) * (X - px) >= -1e-12
    w = forma.espessura(X, Y) * (P / forma.volume) * ((x1 - x0) * (y1 - y0) / n ** 2)
    return q - float(w[dentro].sum())


# --- verificações -----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Contorno:
    nome: str                   # "C" ou "C′"
    d: float
    u: float
    F: float                    # FSd (kN)
    tau_sd: float               # kPa
    tau_rd: float | None        # kPa; None: não verificado
    modelo: str = "interno"     # interno | borda | canto | recortado | ""
    u_red: float | None = None
    e_estrela: float | None = None
    motivo: str = ""

    @property
    def atende(self) -> bool | None:
        return None if self.tau_rd is None else self.tau_sd <= self.tau_rd + 1e-9


def bordas(caixa, B, L, r: float = 0.0):
    """Bordas da base (eixo, sinal) que tocam a face do pilar (r = 0) ou cortam o contorno afastado r."""
    x0, x1, y0, y1 = caixa
    out = []
    for eixo, (lo, hi), lim in ((0, (x0, x1), B / 2), (1, (y0, y1), L / 2)):
        if r == 0:                                       # face rente à borda
            mais, menos = hi >= lim - TOL_BORDA, lo <= -lim + TOL_BORDA
        else:                                            # contorno afastado r passa da borda
            mais, menos = hi + r > lim + TOL_BORDA, lo - r < -lim - TOL_BORDA
        if mais:
            out.append((eixo, 1))
        if menos:
            out.append((eixo, -1))
    return out


def _d_contorno(forma: fx.Forma, caixa, r: float, cobrimento: float, phi_mm: float) -> float:
    """d no contorno afastado r: o menor nos quatro pontos sobre os eixos do pilar (a favor da segurança)."""
    x0, x1, y0, y1 = caixa
    xc, yc = (x0 + x1) / 2, (y0 + y1) / 2
    pts = [(x1 + r, yc), (x0 - r, yc), (xc, y1 + r), (xc, y0 - r)]
    pts = [(min(max(x, -forma.B / 2), forma.B / 2), min(max(y, -forma.L / 2), forma.L / 2)) for x, y in pts]
    return min(float(forma.espessura(x, y)) for x, y in pts) - cobrimento - phi_mm / 1000


def contorno_c(forma, contato, P, caixa, N, Mx, My, d, mat) -> Contorno:
    pilar = caixa_em_poligono(caixa)
    x0, x1, y0, y1 = caixa
    centro = ((x0 + x1) / 2, (y0 + y1) / 2)
    u, wpx, wpy = perimetro(pilar, centro, forma.B, forma.L)
    F = max(0.0, N - reacao_no_poligono(forma, contato, P, pilar))
    bx, by = x1 - x0, y1 - y0
    if u <= 1e-9:      # SapataCalc: perímetro C nulo, indeterminado
        return Contorno("C", d, 0.0, F, 0.0, None, "", motivo="perímetro C nulo")
    t = (F / (u * d) + (coef_k(bx / by) * abs(My) / (wpx * d) if wpx > 0 else 0.0)
         + (coef_k(by / bx) * abs(Mx) / (wpy * d) if wpy > 0 else 0.0))
    return Contorno("C", d, u, F, t, tau_rd2(mat))


def contorno_c1(forma, contato, P, caixa, N, Mx, My, d, rho, mat) -> Contorno:
    """C′ a 2d: pilar interno, de borda ou de canto (19.5.2.2 a 19.5.2.4), ou recortado pela borda."""
    B, L = forma.B, forma.L
    x0, x1, y0, y1 = caixa
    centro = ((x0 + x1) / 2, (y0 + y1) / 2)
    dims = (x1 - x0, y1 - y0)
    r = 2 * d
    poly = offset_convexo(caixa_em_poligono(caixa), r)
    u, wpx, wpy = perimetro(poly, centro, B, L)
    if u <= 1e-6:
        return Contorno("C′", d, 0.0, 0.0, 0.0, None, "", motivo="C′ fora da sapata")
    F = max(0.0, N - reacao_no_poligono(forma, contato, P, poly))
    trd = tau_rd1(d, rho, mat)
    cortes, rentes = bordas(caixa, B, L, r), bordas(caixa, B, L)
    M, W = (abs(My), abs(Mx)), (wpx, wpy)
    if not cortes or (cortes and not rentes):
        t = F / (u * d) + sum(coef_k(dims[e] / dims[1 - e]) * M[e] / (W[e] * d) for e in (0, 1) if W[e] > 0)
        return Contorno("C′", d, u, F, t, trd, "recortado" if cortes else "interno")
    if not set(cortes) <= set(rentes):
        return Contorno("C′", d, u, F, 0.0, None, "", motivo="C′ cortado por uma borda da sapata que não toca o "
                        "pilar, com o pilar em outra borda: fora de 19.5.2.3 e 19.5.2.4")
    if len({e for e, _ in rentes}) < len(rentes):
        return Contorno("C′", d, u, F, 0.0, None, "", motivo="pilar encostado em bordas opostas da sapata")
    semi = [(e, s, s * (centro[e] - s * dims[e] / 2) + min(1.5 * d, 0.5 * dims[e])) for e, s in rentes]
    ured = sx = sy = 0.0
    for a, b, comp in _segmentos(poly, B, L, semi):
        ured += comp
        sx += (a[0] + b[0]) / 2 * comp
        sy += (a[1] + b[1]) / 2 * comp
    ecc = (abs(sx / ured - centro[0]), abs(sy / ured - centro[1]))
    taus = []
    for e, _s in rentes:
        o = 1 - e
        m1 = max(M[e] - F * ecc[e], 0.0)
        t = F / (ured * d) + (coef_k(dims[e] / dims[o]) * m1 / (W[e] * d) if W[e] > 0 else 0.0)
        if len(rentes) == 1:
            t += coef_k(dims[o] / (2 * dims[e])) * M[o] / (W[o] * d) if W[o] > 0 else 0.0
        taus.append(t)
    e = rentes[0][0]
    return Contorno("C′", d, u, F, max(taus), trd, "borda" if len(rentes) == 1 else "canto", ured, ecc[e])


@dataclass(frozen=True)
class ResultadoPuncao:
    c: Contorno
    c1: Contorno | None         # None na rígida (22.6.2.2)
    rho: float

    @property
    def atende(self) -> bool | None:
        if self.c.atende is False or (self.c1 is not None and self.c1.atende is False):
            return False
        if self.c1 is not None and self.c1.atende is None:
            return None
        return self.c.atende


def verificar(forma: fx.Forma, caixa, contato: ct.Contato, peso_proprio: float, N: float, Mx: float, My: float,
              mat: fx.Materiais, cobrimento: float, phi_mm: float, rho: float, rigida: bool) -> ResultadoPuncao:
    """Punção do pilar de caixa `caixa` (sistema do centro da base) com os esforços dele (N, Mx, My no sistema local,
    convenção dos blocos) numa combinação de cálculo. `rho` = √(ρx·ρy) da armadura inferior adotada."""
    d = _d_contorno(forma, caixa, 0.0, cobrimento, phi_mm)
    c = contorno_c(forma, contato, peso_proprio, caixa, N, Mx, My, d, mat)
    if rigida:
        return ResultadoPuncao(c, None, rho)
    d1 = _d_contorno(forma, caixa, 2 * d, cobrimento, phi_mm)
    return ResultadoPuncao(c, contorno_c1(forma, contato, peso_proprio, caixa, N, Mx, My, d1, rho, mat), rho)
