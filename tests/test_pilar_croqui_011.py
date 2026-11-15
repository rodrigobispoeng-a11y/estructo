"""Croqui do estribo e laço do estribo suplementar como na prancha 011 do escritório (pedidos de 15/11/2026, D-355).

Oráculo: medidas tiradas à mão do DXF 011 (privado/REF-PRANCHAS, fora do repositório), em cm de papel na escala 1:25:
estribo deitado 1,00 × 0,36 com a primeira perna do gancho de 0,36 a 120° saindo do canto de baixo à esquerda e a
segunda de 0,33 a 30°; o lado curto para 0,03 antes do canto. Em metros de modelo (× 25 / 100): perna 2 = 0,0825 e
folga = 0,0075."""
import math

import pytest

from estructo.aplicacoes.pilar_desenho import _croqui_estribo, _laco_grampo


def test_estribo_deitado_como_na_011():
    pts, (meio, normal, ang) = _croqui_estribo(0.25, 0.09)
    # vértice: 0,09 a 120° do canto (0, 0) = (−0,045; 0,07794); ponta: + 0,0825 a 30° = (0,02645; 0,11919)
    assert pts[1] == pytest.approx((-0.045, 0.0779423), abs=1e-6)
    assert pts[0] == pytest.approx((0.0264471, 0.1191923), abs=1e-6)
    assert pts[2:] == [(0.0, 0.0), (0.25, 0.0), (0.25, 0.09), (0.0, 0.09), (0.0, 0.0075)]
    # a cota do lado curto no meio da primeira perna, lida a −60° (300°, como o «9» da 011), para fora (esquerda)
    assert meio == pytest.approx((-0.0225, 0.0389711), abs=1e-6)
    assert math.degrees(ang) == pytest.approx(-60.0)
    assert normal[0] < 0


def test_estribo_em_pe_e_o_deitado_girado():
    pts, (meio, normal, ang) = _croqui_estribo(0.14, 0.44)
    # girado de −90°: (u, v) → (v, 0,44 − u); o gancho sai do canto de cima à esquerda e corre sobre o lado de cima
    # vértice deitado (−0,07; 0,12124) → (0,12124; 0,51); ponta (0,0014471; 0,16249) → (0,16249; 0,4385529)
    assert pts[1] == pytest.approx((0.1212436, 0.51), abs=1e-6)
    assert pts[0] == pytest.approx((0.1624936, 0.4385529), abs=1e-6)
    assert pts[2:] == [(0.0, 0.44), (0.0, 0.0), (0.14, 0.0), (0.14, 0.44), (0.0075, 0.44)]
    assert math.degrees(ang) == pytest.approx(30.0)
    assert normal[1] > 0                     # a cota fica por cima da perna


def test_laco_do_suplementar_abraca_as_duas_barras():
    laco = _laco_grampo(0.0, 1.0, 0.1, 0.2, lados=4)
    assert laco[0] == pytest.approx((0.2, -0.1)) and laco[-1] == pytest.approx((0.8, -0.1))
    # meia volta em torno da barra da esquerda (centro 0) passando por (−0,1; 0) e chegando em (0; 0,1)
    assert (pytest.approx(-0.1), pytest.approx(0.0, abs=1e-12)) == laco[3]
    assert laco[5] == pytest.approx((0.0, 0.1), abs=1e-12)
    assert laco[6] == pytest.approx((1.0, 0.1), abs=1e-12)          # o lado inteiro em cima
    assert laco[8] == pytest.approx((1.1, 0.0), abs=1e-12)
    # a perna nunca passa do meio do vão
    assert _laco_grampo(0.0, 0.1, 0.01, 0.5)[0][0] == pytest.approx(0.04)
