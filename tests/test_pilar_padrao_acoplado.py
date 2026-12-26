"""U.6c — pilar-padrão acoplado a N-M-1/r (15.8.3.3.4), com a formulação de segurança da 15.3.1 (D-223).

Oráculo: equilíbrio escalar da seção com o bloco parábola-retângulo fechado (as mesmas contas à mão do U.4,
copiadas aqui), a curvatura do momento achada por bisseção escalar e o ponto fixo do pilar-padrão por bisseção
escalar; nada passa pelo integrador por Green nem pelo código do U.4/U.6c.
"""
import math

import pytest
from scipy.optimize import brentq

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.pilar_padrao import ForaDoDominio, acoplado_nm1r

B, H, YB = 0.20, 0.50, 0.21
FCD = 30_000 / 1.4
FYD = 500_000 / 1.15
ES = 210_000_000.0
AS_CAMADA = 2 * math.pi * 0.008 ** 2
SCD2 = 1.10 * 0.85 * FCD                    # pico do diagrama de 2ª ordem (hipótese da D-223)


def secao():
    return SecaoConcreto.retangular(Concreto(30), B, H, [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-YB, YB)])


def sigma_aco(e):
    return max(-FYD, min(FYD, ES * e))


def sigma_conc(e):
    if e <= 0:
        return 0.0
    t = min(e / 2e-3, 1.0)
    return SCD2 * (1 - (1 - t) ** 2)


def bloco(et, x):
    r = 2e-3 / et
    if et >= 2e-3:
        a0, a1 = 1 - r / 3, 0.5 - r * r / 12
    else:
        a0, a1 = 1 / r - 1 / (3 * r * r), 2 / (3 * r) - 1 / (4 * r * r)
    return SCD2 * B * x * a0, x * (1 - a1 / a0)


def momento_mao(n, k):
    d1, d = H / 2 - YB, H / 2 + YB

    def forca(x):
        et = k * x
        e1, e2 = et - k * d1, et - k * d
        return (bloco(et, x)[0] + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1))
                + AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2)) - n)

    x = brentq(forca, 1e-6, H, xtol=1e-15)
    et = k * x
    e1, e2 = et - k * d1, et - k * d
    cc, a = bloco(et, x)
    return (cc * (H / 2 - a) + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1)) * YB
            - AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2)) * YB)


def test_acoplado_contra_conta_a_mao():
    """Nd = 220 kN (N da curva = 200), ℓe = 12 m na direção forte (h = 0,50, λ = 83,1), αb = 1, M1d,A = 40 kN·m.
    Ponto fixo à mão: M = 40 + 220·144/10·1/r(M/1,1), com 1/r achado na relação momento-curvatura escalar (linha
    neutra dentro da seção em todo o trecho usado)."""
    nd, le, m1 = 220.0, 12.0, 40.0
    fator = nd * le * le / 10.0

    def k_de(m):                                         # 1/r com momento m na curva de N = 220/1,1 = 200
        return brentq(lambda k: momento_mao(nd / 1.1, k) - m, 6e-4, 0.03, xtol=1e-16)

    md = brentq(lambda m: m - m1 - fator * k_de(m / 1.1), m1, 80.0, xtol=1e-12)
    r = acoplado_nm1r(secao(), nd=nd, beta=math.pi / 2, le=le, lam=le * math.sqrt(12) / H, m1d_a=m1, alfa_b=1.0)
    assert r.md_tot == pytest.approx(md, rel=1e-7)
    assert r.curvatura == pytest.approx(k_de(md / 1.1), rel=1e-7)
    assert r.m2 == pytest.approx(md - m1, rel=1e-6)


def test_acoplado_recusas():
    s = secao()
    with pytest.raises(ForaDoDominio, match="140"):
        acoplado_nm1r(s, nd=600.0, beta=math.pi / 2, le=21.0, lam=145.0, m1d_a=30.0, alfa_b=1.0)
    # 90 < λ ≤ 140 sem a fluência incluída: recusa (15.8.4 obrigatória)
    with pytest.raises(ForaDoDominio, match="fluência"):
        acoplado_nm1r(s, nd=220.0, beta=math.pi / 2, le=17.3, lam=17.3 * math.sqrt(12) / H, m1d_a=40.0, alfa_b=1.0)
    # força normal acima da capacidade: recusa com a razão
    with pytest.raises(ForaDoDominio, match="N-M-1/r"):
        acoplado_nm1r(s, nd=3200.0, beta=math.pi / 2, le=6.0, lam=6.0 * math.sqrt(12) / H, m1d_a=40.0, alfa_b=1.0)
    # carga alta e muito esbelto: a curva não sustenta o momento pedido
    with pytest.raises(ForaDoDominio, match="estabilidade"):
        acoplado_nm1r(s, nd=1800.0, beta=math.pi / 2, le=19.0, lam=19.0 * math.sqrt(12) / H, m1d_a=80.0,
                      alfa_b=1.0, fluencia_incluida=True)


def test_acoplado_minimo_de_primeira_ordem():
    """αb = 0,4: 0,4·40 + M2 fica abaixo de M1d,A = 40, e vale o ≥ M1d,A (15.8.3.3.4 com as definições da 15.8.3.3.2)."""
    r = acoplado_nm1r(secao(), nd=220.0, beta=math.pi / 2, le=12.0, lam=12.0 * math.sqrt(12) / H, m1d_a=40.0,
                      alfa_b=0.4)
    assert r.md_tot == pytest.approx(40.0)
    assert r.m2 < 40.0 - 16.0
