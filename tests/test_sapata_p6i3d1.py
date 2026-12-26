"""P.6i3d1: contato rígido unilateral da sapata e verificações do solo.

Oráculos à mão (resistência dos materiais, distribuição linear na base rígida; ex, ey excentricidades da resultante):
- centrada: q = N/(B·L);
- uma direção dentro do núcleo central (|ex| ≤ B/6): q = N/(B·L)·(1 ± 6·ex/B);
- uma direção fora do núcleo: contato num trecho de 3·(B/2 − ex), qmax = 2·N/(3·L·(B/2 − ex)) (triângulo de
  pressões com a resultante no terço);
- duas direções dentro do núcleo (q ≥ 0 nos quatro cantos): q = N/(B·L)·(1 ± 6·ex/B ± 6·ey/L);
- duas direções com descolamento: em geral sem fórmula fechada simples; o oráculo é o equilíbrio, conferido por
  integração numérica independente (grade de 400 × 400 pontos) de q = max(0, a + b·x + c·y) na base. A exceção é o
  triângulo de canto, com fórmula fechada (`test_triangulo_de_canto`).
"""
import math

import numpy as np
import pytest

from estructo.fundacoes.sapatas import contato as ct

B, L, N = 2.0, 3.0, 1200.0          # m, m, kN


def test_centrada():
    c = ct.resolver(B, L, N, 0.0, 0.0)
    assert (c.qmax, c.qmin) == pytest.approx((200.0, 200.0))
    assert c.fracao == pytest.approx(1.0)


def test_uma_direcao_dentro_do_nucleo():
    ex = 0.20                                   # B/6 = 0,333
    c = ct.resolver(B, L, N, ex, 0.0)
    assert c.qmax == pytest.approx(200.0 * (1 + 6 * 0.20 / 2.0))   # 320
    assert c.qmin == pytest.approx(200.0 * (1 - 6 * 0.20 / 2.0))   # 80
    assert c.fracao == pytest.approx(1.0)


def test_uma_direcao_fora_do_nucleo():
    ex = 0.50
    c = ct.resolver(B, L, N, ex, 0.0)
    comprimento = 3 * (B / 2 - ex)              # 1,50 m
    assert c.qmax == pytest.approx(2 * N / (3 * L * (B / 2 - ex)))  # 533,33 kPa
    assert c.qmin == pytest.approx(0.0, abs=1e-9)
    assert c.fracao == pytest.approx(comprimento / B)              # 0,75


def test_duas_direcoes_dentro_do_nucleo():
    ex, ey = 0.10, 0.15                          # 6ex/B + 6ey/L = 0,3 + 0,3 = 0,6 < 1
    c = ct.resolver(B, L, N, ex, ey)
    assert c.qmax == pytest.approx(200.0 * (1 + 0.3 + 0.3))
    assert c.qmin == pytest.approx(200.0 * (1 - 0.3 - 0.3))
    assert c.pressao(-B / 2, L / 2) == pytest.approx(200.0 * (1 - 0.3 + 0.3))


@pytest.mark.parametrize("ex, ey", [(0.45, 0.60), (-0.30, 0.90), (0.62, -0.20)])
def test_duas_direcoes_com_descolamento_equilibra(ex, ey):
    c = ct.resolver(B, L, N, ex, ey)
    n = 400
    xs = (np.arange(n) + 0.5) / n * B - B / 2
    ys = (np.arange(n) + 0.5) / n * L - L / 2
    X, Y = np.meshgrid(xs, ys)
    q = c.pressao(X, Y)
    dA = (B / n) * (L / n)
    assert q.sum() * dA == pytest.approx(N, rel=1e-4)
    assert (q * X).sum() * dA == pytest.approx(N * ex, rel=1e-4)
    assert (q * Y).sum() * dA == pytest.approx(N * ey, rel=1e-4)
    assert c.fracao < 1.0 and c.qmin == pytest.approx(0.0, abs=1e-9)
    assert c.qmax == pytest.approx(q.max(), rel=2e-2)


def test_triangulo_de_canto():
    """Resultante no canto: ex = 0,8 e ey = 1,2, a 0,2 e 0,3 das bordas. O contato é o triângulo do canto e as pressões
    formam um tetraedro (q nulo na hipotenusa, máximo no canto). O centroide do tetraedro é a média dos 4 vértices (o
    canto conta duas vezes: na base e no ápice), a 1/4 de cada cateto a partir do canto: catetos 4·0,2 = 0,8 e
    4·0,3 = 1,2, área 0,48, fração 0,48/6 = 0,08; volume qmax·0,48/3 = N dá qmax = 3·1200/0,48 = 7500 kPa."""
    c = ct.resolver(B, L, N, 0.8, 1.2)
    assert c.fracao == pytest.approx(0.08) and c.qmax == pytest.approx(7500.0)


@pytest.mark.parametrize("u, v", [(0.9995, 0.0), (0.9986, 0.202), (-0.328, -0.9996)])
def test_resultante_quase_na_borda_converge(u, v):
    """Revisão P.6i3d1: com o critério 1e-12 estes casos não convergiam (o SapataCalc usa 1e-10)."""
    c = ct.resolver(B, L, N, u * B / 2, v * L / 2)
    assert c.residuo < 1e-10 and 0 < c.fracao < 0.5            # quase na borda: não atende nenhuma área mínima
    assert not ct.verificar_area(c, "cálculo").atende


def test_resultante_fora_da_base_e_recusada():
    with pytest.raises(ValueError, match="fora"):
        ct.resolver(B, L, N, 1.0, 0.0)
    with pytest.raises(ValueError, match="positiv"):
        ct.resolver(B, L, -10.0, 0.0, 0.0)


# --- verificações do solo -----------------------------------------------------------------------------------------
def test_area_comprimida_minima():
    """NBR 6122:2022, 7.6.2: ≥ 2/3 da área nas combinações características e ≥ 50 % nas de cálculo. Com ex = 0,50 em
    B = 2,00 a fração é 0,75: atende as duas; com ex = 0,70 é 3·0,30/2 = 0,45: não atende nenhuma."""
    c = ct.resolver(B, L, N, 0.50, 0.0)
    assert ct.verificar_area(c, "característica").atende and ct.verificar_area(c, "cálculo").atende
    c = ct.resolver(B, L, N, 0.70, 0.0)
    assert c.fracao == pytest.approx(0.45)
    v = ct.verificar_area(c, "característica")
    assert not v.atende and v.limite == pytest.approx(2 / 3)
    assert not ct.verificar_area(c, "cálculo").atende
    c = ct.resolver(B, L, N, B / 6, 0.0)                 # ex = B/6, no limite do núcleo: fração 1,00
    assert ct.verificar_area(c, "característica").atende


def test_pressao_de_borda_e_vento():
    """σmax = 320 kPa (ex = 0,20). σadm = 300: não atende; com o vento como principal, limite 1,15·300 = 345 (NBR
    6122:2022, 6.3.2): atende."""
    c = ct.resolver(B, L, N, 0.20, 0.0)
    v = ct.verificar_pressao(c, 300.0)
    assert not v.atende and v.limite == pytest.approx(300.0)
    v = ct.verificar_pressao(c, 300.0, vento_principal=True)
    assert v.atende and v.limite == pytest.approx(345.0)
    assert ct.verificar_pressao(c, None).atende is None           # sem σadm: não verificado
    assert ct.verificar_pressao(c, 300.0, natureza="cálculo").atende is None   # σadm só nas características
    with pytest.raises(ValueError):
        ct.verificar_pressao(c, 300.0, natureza="caracteristica")
    assert math.isclose(v.valor, 320.0)


def test_atende_e_bool_do_python():
    """Revisão P.6i3d5a: `atende` é bool do Python (não numpy), para `is False` na Central funcionar."""
    c = ct.resolver(B, L, N, 0.70, 0.0)
    assert ct.verificar_area(c, "característica").atende is False
    assert ct.verificar_pressao(c, 100.0).atende is False
