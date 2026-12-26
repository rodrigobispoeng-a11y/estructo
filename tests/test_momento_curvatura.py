"""U.4 — relação momento-curvatura e rigidez secante (NBR 6118:2023, 15.3.1).

Oráculos (D-235): integral fechada da parábola sobre o retângulo todo comprimido; equilíbrio escalar com o bloco
parábola-retângulo fechado (mesma função do teste do U.3, ∫f du e ∫f·u du) para o ponto último e para a curva
inteira, sem o integrador por Green; simetria.
"""
import math

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.optimize import brentq

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto, esforcos
from estructo.concreto.secao.momento_curvatura import (curva_momento_curvatura, curvatura_ultima,
                                                        ponto_com_curvatura, rigidez_secante)

B, H, YB = 0.20, 0.50, 0.21
FCD = 30_000 / 1.4
FYD = 500_000 / 1.15
ES = 210_000_000.0
AS_CAMADA = 2 * math.pi * 0.008 ** 2


def secao(diagrama="elu"):
    return SecaoConcreto.retangular(Concreto(30, diagrama=diagrama), B, H,
                                    [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-YB, YB)])


def sigma_aco(e):
    return max(-FYD, min(FYD, ES * e))


def bloco(et, x, scd):
    """Resultante e distância à borda do bloco parábola-retângulo (n = 2, εc2 = 2‰), borda a εt, linha neutra x."""
    r = 2e-3 / et
    if et >= 2e-3:
        a0, a1 = 1 - r / 3, 0.5 - r * r / 12
    else:
        a0, a1 = 1 / r - 1 / (3 * r * r), 2 / (3 * r) - 1 / (4 * r * r)
    return scd * B * x * a0, x * (1 - a1 / a0)


def sigma_conc(e, scd):
    if e <= 0:
        return 0.0
    t = min(e / 2e-3, 1.0)
    return scd * (1 - (1 - t) ** 2)


def mao(n, k, scd):
    """Momento (em relação ao centro) com curvatura k e força normal n, compressão do lado +y: acha a linha
    neutra x pelo equilíbrio escalar e devolve (M, x, εtopo)."""
    d1, d = H / 2 - YB, H / 2 + YB

    def forca(x):
        et = k * x
        e1, e2 = et - k * d1, et - k * d
        cc = bloco(et, x, scd)[0] if x > 0 else 0.0
        return cc + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1, scd)) + AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2, scd)) - n

    x = brentq(forca, 1e-6, H, xtol=1e-15)
    et = k * x
    e1, e2 = et - k * d1, et - k * d
    cc, a = bloco(et, x, scd)
    m = (cc * (H / 2 - a) + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1, scd)) * YB
         - AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2, scd)) * YB)
    return m, x, et


def test_parabola_inteira_comprimida_fechada():
    """Concreto só, todo no trecho parabólico: σ = σp(2ε/εc2 − ε²/εc2²) integrada à mão no retângulo b × h."""
    b, h = 0.2, 0.4
    s = SecaoConcreto.retangular(Concreto(30), b, h)
    sp, ec2 = 0.85 * FCD, 2e-3
    e0, k = 1e-3, 4e-3                                   # ε de 0,2‰ a 1,8‰
    n = sp * b * (2 * e0 * h / ec2 - (e0 ** 2 * h + k ** 2 * h ** 3 / 12) / ec2 ** 2)
    m = sp * b * (2 * k * h ** 3 / 12 / ec2 - 2 * e0 * k * h ** 3 / 12 / ec2 ** 2)
    q = ponto_com_curvatura(s, n, math.pi / 2, k)
    assert q.plano.e0 == pytest.approx(e0, rel=1e-9)
    assert q.momento == pytest.approx(m, rel=1e-9)
    assert q.alfa == pytest.approx(math.pi / 2)


@pytest.mark.parametrize("n", [300.0, 900.0])
def test_curva_contra_equilibrio_escalar(n):
    """Pontos da curva com o diagrama de 2ª ordem (pico 1,10·0,85·fcd, D-223) contra a conta à mão."""
    s = secao("segunda_ordem")
    scd = 1.10 * 0.85 * FCD
    pts = curva_momento_curvatura(s, n, math.pi / 2, n_pontos=12)
    assert len(pts) >= 12
    conferidos = 0
    for q in pts[1:]:
        if q.plano.e0 - q.plano.phi_x * H / 2 >= 0.0:      # seção toda comprimida: fora do alcance da conta à mão
            continue
        conferidos += 1
        m, x, _ = mao(n, q.curvatura, scd)
        assert q.momento == pytest.approx(m, rel=1e-8)
        assert -q.plano.e0 / q.plano.phi_x == pytest.approx(H / 2 - x, rel=1e-8)
    assert conferidos >= 8


def test_curvatura_ultima_pivo_b_a_mao():
    """N = 600 kN: a ruína é pelo concreto (εcu = 3,5‰ na borda); k_u = εcu/x com x do equilíbrio escalar."""
    s = secao("segunda_ordem")
    scd = 1.10 * 0.85 * FCD
    d1, d = H / 2 - YB, H / 2 + YB

    def forca(x):
        et, k = 3.5e-3, 3.5e-3 / x
        e1, e2 = et - k * d1, et - k * d
        return (bloco(et, x, scd)[0] + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1, scd))
                + AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2, scd)) - 600.0)

    x = brentq(forca, 0.05, H, xtol=1e-15)
    u = curvatura_ultima(s, 600.0, math.pi / 2)
    assert u.curvatura == pytest.approx(3.5e-3 / x, rel=1e-9)
    assert u.momento == pytest.approx(mao(600.0, 3.5e-3 / x, scd)[0], rel=1e-8)


def test_rigidez_secante_figura_15_1_a_mao():
    """NRd = 660 kN: MRd pela conta à mão do ELU (εcu na borda, 0,85·fcd); B na curva de 2ª ordem com
    N = NRd/1,1 e M = MRd/1,1, curvatura achada por bisseção escalar sobre a conta à mão."""
    n_rd = 660.0
    d1, d = H / 2 - YB, H / 2 + YB
    scd = 0.85 * FCD

    def forca(x):
        et, k = 3.5e-3, 3.5e-3 / x
        e1, e2 = et - k * d1, et - k * d
        return (bloco(et, x, scd)[0] + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1, scd))
                + AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2, scd)) - n_rd)

    x = brentq(forca, 0.05, H, xtol=1e-15)
    m_rd = mao(n_rd, 3.5e-3 / x, scd)[0]
    def tem_linha_neutra(k):                               # a conta à mão vale com a linha neutra dentro da seção
        try:
            mao(n_rd / 1.1, k, 1.1 * scd)
            return True
        except ValueError:
            return False
    k_lo = next(k for k in np.geomspace(1e-4, 1e-1, 300) if tem_linha_neutra(k))
    k_b = brentq(lambda k: mao(n_rd / 1.1, k, 1.1 * scd)[0] - m_rd / 1.1, k_lo, 3.5e-3 / 0.05, xtol=1e-16)
    ei = m_rd / 1.1 / k_b
    r = rigidez_secante(secao(), n_rd, math.pi / 2)
    assert r.m_rd == pytest.approx(m_rd, rel=1e-9)
    assert r.curvatura_b == pytest.approx(k_b, rel=1e-8)
    assert r.ei_sec == pytest.approx(ei, rel=1e-8)
    assert r.kappa == pytest.approx(ei / (B * H * H ** 2 * FCD), rel=1e-8)      # κ = EI/(Ac·h²·fcd), Ac = b·h


def test_simetria_no_quadrado_e_obliqua_em_l():
    c = Concreto(30, diagrama="segunda_ordem")
    q = SecaoConcreto.retangular(c, 0.4, 0.4, [Barra(x, y, 20.0) for x in (-0.15, 0.15) for y in (-0.15, 0.15)])
    a = ponto_com_curvatura(q, 1000.0, 0.0, 8e-3)
    b = ponto_com_curvatura(q, 1000.0, math.pi / 2, 8e-3)
    assert a.momento == pytest.approx(b.momento, rel=1e-10)
    # L sem barras, coordenadas no centroide: a curvatura não é paralela ao momento, mas o momento fica em β
    pol = np.array([(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)])
    cx, cy = SecaoConcreto(c, [pol]).centroide
    L = SecaoConcreto(c, [pol - (cx, cy)])
    beta = math.radians(20)
    p = ponto_com_curvatura(L, 1500.0, beta, 3e-3)
    r = esforcos(L, p.plano)
    assert r.n == pytest.approx(1500.0, rel=1e-9)
    assert math.atan2(r.mx, r.my) == pytest.approx(beta, abs=1e-9)
    assert abs(p.alfa - beta) > 1e-3


def test_curvatura_ultima_pivo_a_a_mao():
    """N = −100 kN: a ruína é pela barra tracionada (−10‰ a d = 46 cm); x pelo equilíbrio escalar."""
    s = secao("segunda_ordem")
    scd = 1.10 * 0.85 * FCD
    d1, d = H / 2 - YB, H / 2 + YB

    def forca(x):
        k = 10e-3 / (d - x)
        et = k * x
        e1 = et - k * d1
        return (bloco(et, x, scd)[0] + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1, scd))
                + AS_CAMADA * sigma_aco(-10e-3) + 100.0)

    x = brentq(forca, 1e-4, 0.2, xtol=1e-15)
    k = 10e-3 / (d - x)
    u = curvatura_ultima(s, -100.0, math.pi / 2)
    assert u.curvatura == pytest.approx(k, rel=1e-9)
    assert u.momento == pytest.approx(mao(-100.0, k, scd)[0], rel=1e-8)


@pytest.mark.parametrize("n", [2000.0, 2200.0])
def test_curvatura_ultima_pivo_c_dominio_5(n):
    """Seção toda comprimida: ruína com εc2 = 2‰ a 3/7·h da borda (pivô C). N e M integrados em y por quad
    (independente do Green), mais as barras; k achado por bisseção escalar."""
    s = secao("segunda_ordem")
    scd = 1.10 * 0.85 * FCD
    y_c = H / 2 - 3 / 7 * H

    def esforcos_mao(k):
        e0 = 2e-3 - k * y_c

        def eps(y):
            return e0 + k * y
        quina = [y for y in ((2e-3 - e0) / k,) if -H / 2 < y < H / 2]     # ε = εc2: quina do integrando
        nc = quad(lambda y: sigma_conc(eps(y), scd) * B, -H / 2, H / 2, points=quina or None, epsabs=1e-12,
                  epsrel=1e-13, limit=200)[0]
        mc = quad(lambda y: sigma_conc(eps(y), scd) * B * y, -H / 2, H / 2, points=quina or None, epsabs=1e-12,
                  epsrel=1e-13, limit=200)[0]
        ns = ms = 0.0
        for y in (-YB, YB):
            f = AS_CAMADA * (sigma_aco(eps(y)) - sigma_conc(eps(y), scd))
            ns, ms = ns + f, ms + f * y
        return nc + ns, mc + ms

    k = brentq(lambda k: esforcos_mao(k)[0] - n, 1e-7, 2e-3 / (H / 2 + y_c), xtol=1e-16)
    assert 2e-3 - k * y_c - k * H / 2 >= 0.0                    # borda oposta comprimida: domínio 5
    u = curvatura_ultima(s, n, math.pi / 2)
    assert u.curvatura == pytest.approx(k, rel=1e-7)
    assert u.momento == pytest.approx(esforcos_mao(k)[1], rel=1e-7)
