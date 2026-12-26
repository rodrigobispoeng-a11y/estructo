"""Capacidade de carga de sapata retangular pela equação geral, em condição drenada ou não drenada.

    qult = c·Nc·sc·dc·ic + q·Nq·sq·dq·iq + 0,5·γef·B′·Nγ·sγ·dγ·iγ

Fatores de capacidade de Vesic (1973), na forma de Bowles (1996, Tabelas 4-4 e 4-5) e Das:
Nq = e^(π·tgφ)·tg²(45° + φ/2), Nc = (Nq − 1)·cotgφ (π + 2 para φ = 0), Nγ = 2(Nq + 1)·tgφ.
Área efetiva de Meyerhof: B′ = menor e L′ = maior entre B − 2|ex| e L − 2|ey|, com ex = My/N e
ey = −Mx/N. Forma de De Beer na versão de Vesic; profundidade de Hansen (1970), opcional;
inclinação de Vesic com expoente m pela direção de H em relação a L′. Nível d'água pela regra
usual (Das, 3.6; Bowles, 1996): γ′ = γsat − γw abaixo da água e interpolação linear de γef entre
Df e Df + B′.

Hipóteses registradas (auditoria geotécnica): k = Df/B dos fatores de profundidade com a menor
dimensão real B, não B′ (G10); na análise φ = 0 com N.A. acima da base, q é tomado em tensão
efetiva, a favor da segurança (em tensões totais seria q = γ·zw + γsat·(Df − zw); G15); a carga N
comparada é a total, sem descontar a subpressão u·A, também a favor da segurança (G3). Su = 10·N
(Teixeira & Godoy, 1996) pode superar Stroud (1974), Su ≈ 4–6·N₆₀; prefira Su de ensaio quando
a camada governar (G12).

Unidades: kN, m, kPa, kN/m³; ângulos em graus na interface.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

FONTE = ('Vesic (1973) e Bowles (1996, Tabelas 4-4/4-5): fatores, forma e inclinação; '
         'Hansen (1970): profundidade; Meyerhof: área efetiva; Das, 3.6: nível d\'água')


def fatores(phi_graus: float) -> tuple[float, float, float]:
    """(Nc, Nq, Nγ) de Vesic para o ângulo de atrito φ em graus."""
    if phi_graus < 0 or phi_graus >= 90:
        raise ValueError('Ângulo de atrito fora do intervalo 0 ≤ φ < 90°.')
    if phi_graus == 0:
        return math.pi + 2.0, 1.0, 0.0
    t = math.tan(math.radians(phi_graus))
    nq = math.exp(math.pi * t) * math.tan(math.radians(45.0 + phi_graus / 2.0)) ** 2
    return (nq - 1.0) / t, nq, 2.0 * (nq + 1.0) * t


@dataclass(frozen=True)
class Solo:
    """Solo de apoio. c em kPa, φ em graus, γ e γsat em kN/m³, nível d'água em m a partir da
    superfície (None: profundo). γsat só é exigido quando a água influi na capacidade."""
    c: float
    phi: float
    gamma: float
    gamma_sat: float | None
    nivel_agua: float | None
    profundidade_fatores: bool
    fonte: str


@dataclass(frozen=True)
class Capacidade:
    """Resultado da equação geral. ex e ey com sinal (ex = My/N, ey = −Mx/N); tensões em kPa."""
    B_ef: float
    L_ef: float
    A_ef: float
    ex: float
    ey: float
    Nc: float
    Nq: float
    Ngama: float
    sc: float
    sq: float
    sg: float
    dc: float
    dq: float
    dg: float
    ic: float
    iq: float
    ig: float
    q: float
    gamma_ef: float
    parcelas: tuple[float, float, float]
    qult: float
    Rult: float
    q_ef: float
    avisos: tuple[str, ...]


def _base_inclinacao(x: float, nome: str, avisos: list[str]) -> float:
    if x < 0.0:
        avisos.append(f'Base de {nome} negativa (H elevado): fator tomado como 0.')
        return 0.0
    return x


def _tensao_e_peso(df: float, b: float, solo: Solo, gamma_w: float) -> tuple[float, float]:
    """Tensão vertical efetiva q na cota de apoio e peso específico γef da parcela de Nγ."""
    zw = solo.nivel_agua
    if zw is None or zw >= df + b:
        return solo.gamma * df, solo.gamma
    if solo.gamma_sat is None:
        raise ValueError('Nível d\'água influi na capacidade de carga: informe γsat do solo.')
    gsub = solo.gamma_sat - gamma_w
    if zw <= df:
        z = max(zw, 0.0)
        return solo.gamma * z + gsub * (df - z), gsub
    return solo.gamma * df, gsub + (zw - df) / b * (solo.gamma - gsub)


def capacidade(B: float, L: float, Df: float, solo: Solo, N: float, Hx: float, Hy: float,
               Mx: float, My: float, gamma_w: float) -> Capacidade:
    """Capacidade de carga da sapata B (em x) × L (em y) apoiada a Df, sob N (compressão
    positiva), Hx, Hy, Mx e My na base, referidos ao centro."""
    if B <= 0 or L <= 0 or Df < 0:
        raise ValueError('Dimensões inválidas: exige-se B > 0, L > 0 e Df ≥ 0.')
    if N <= 0:
        raise ValueError('Carga vertical N deve ser de compressão (N > 0).')
    c, phi = solo.c, solo.phi
    if phi == 0 and c <= 0:
        raise ValueError('Solo sem resistência: c = 0 com φ = 0.')
    avisos: list[str] = []
    if phi > 45:
        avisos.append(f'φ = {phi:g}° acima de 45°, fora do intervalo usual dos fatores.')

    ex, ey = My / N, -Mx / N
    bx, ly = B - 2.0 * abs(ex), L - 2.0 * abs(ey)
    if bx <= 0 or ly <= 0:
        raise ValueError('Resultante fora da base: área efetiva nula (B − 2|ex| ou L − 2|ey| ≤ 0).')
    b, l = min(bx, ly), max(bx, ly)
    b_em_x = bx <= ly                      # direção global de B′
    area = b * l
    nc, nq, ng = fatores(phi)
    t = math.tan(math.radians(phi))
    r = b / l

    # Forma (De Beer, na versão de Vesic)
    sc = 1.0 + r * nq / nc
    sq = 1.0 + r * t
    sg = max(1.0 - 0.4 * r, 0.6)

    # Profundidade (Hansen, 1970)
    dc = dq = dg = 1.0
    if solo.profundidade_fatores and Df > 0:
        # k com a menor dimensão REAL da base (Bowles, 1996, 4-7, nota da Tab. 4-5, a conferir):
        # B′ entra só na forma e em Nγ; Df/B′ seria contra a segurança (auditoria G10)
        b_real = min(B, L)
        k = Df / b_real
        if k > 1.0:
            k = math.atan(k)
            avisos.append('Df/B > 1: fator k de profundidade tomado como arctg(Df/B).')
        if phi > 0:
            dq = 1.0 + 2.0 * t * (1.0 - math.sin(math.radians(phi))) ** 2 * k
            dc = dq - (1.0 - dq) / (nc * t)
        else:
            dc = 1.0 + 0.4 * k

    # Inclinação (Vesic): θ medido a partir de L′
    ic = iq = ig = 1.0
    h = math.hypot(Hx, Hy)
    if h > 0:
        h_b, h_l = (Hx, Hy) if b_em_x else (Hy, Hx)
        sen2 = (h_b / h) ** 2
        m_b = (2.0 + r) / (1.0 + r)
        m_l = (2.0 + 1.0 / r) / (1.0 + 1.0 / r)
        m = m_l * (1.0 - sen2) + m_b * sen2
        if phi > 0:
            base = _base_inclinacao(1.0 - h / (N + area * c / t), 'iq e iγ', avisos)
            iq, ig = base ** m, base ** (m + 1.0)
            ic = _base_inclinacao(iq - (1.0 - iq) / (nc * t), 'ic', avisos)
        else:
            ic = _base_inclinacao(1.0 - m * h / (area * c * nc), 'ic', avisos)

    q, g_ef = _tensao_e_peso(Df, b, solo, gamma_w)
    parcelas = (c * nc * sc * dc * ic, q * nq * sq * dq * iq, 0.5 * g_ef * b * ng * sg * dg * ig)
    qult = sum(parcelas)
    return Capacidade(b, l, area, ex, ey, nc, nq, ng, sc, sq, sg, dc, dq, dg, ic, iq, ig, q, g_ef,
                      parcelas, qult, qult * area, N / area, tuple(avisos))


def fator_seguranca(cap: Capacidade) -> float:
    """Fator de segurança global Rult/N (N = q_ef·A′)."""
    return cap.Rult / (cap.q_ef * cap.A_ef)
