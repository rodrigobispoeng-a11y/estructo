"""Ver › Consultar (Área e CG, Inércia por pontos): oráculo por cálculo manual passo a passo.

Fórmulas de referência: retângulo Ig = b·h³/12 e teorema dos eixos paralelos I = Ig + A·d² (Gere & Goodno, Mecânica
dos Materiais, 7ª ed., apêndice D, casos 1 e 2, e seção 12.5); eixos principais pela seção 12.9 do mesmo livro.
"""
import math

import pytest

from estructo.geometria import propriedades_planas as pp


def test_retangulo_nos_dois_sentidos():
    # b = 2 (em x) e h = 3 (em y), canto em (1, 1): A = 6; CG (2; 2,5); Ix = 2·3³/12 = 4,5; Iy = 3·2³/12 = 2
    ret = [(1, 1), (3, 1), (3, 4), (1, 4)]
    for pts in (ret, ret[::-1]):
        p = pp.de_poligono(pts)
        assert p.area == pytest.approx(6.0)
        assert (p.xg, p.yg) == pytest.approx((2.0, 2.5))
        assert p.ix == pytest.approx(4.5)
        assert p.iy == pytest.approx(2.0)
        assert p.ixy == pytest.approx(0.0, abs=1e-12)
        assert p.principais == pytest.approx((4.5, 2.0, 0.0))


def test_cantoneira_l_com_steiner_feito_a_mao():
    # L de abas 4 × 1 (base [0,4]×[0,1], A1 = 4, CG1 (2; 0,5)) e 1 × 3 (alma [0,1]×[1,4], A2 = 3, CG2 (0,5; 2,5))
    # A = 7; xg = (4·2 + 3·0,5)/7 = 9,5/7; yg = (4·0,5 + 3·2,5)/7 = 9,5/7
    # Ix = 4·1³/12 + 4·(0,5 − 9,5/7)² + 1·3³/12 + 3·(2,5 − 9,5/7)² = 1/3 + 144/49 + 2,25 + 192/49 = 9,440476
    # Iy = 1·4³/12 + 4·(2 − 9,5/7)² + 3·1³/12 + 3·(0,5 − 9,5/7)² = 64/12 + 81/49 + 0,25 + 108/49 = 9,440476
    # Ixy = 4·(4,5/7)·(−6/7) + 3·(−6/7)·(8/7) = −252/49 = −5,142857
    # I1,2 = 9,440476 ± 5,142857 (Ix = Iy); tg 2α = −2·Ixy/0 → 2α = 90°, α = 45° (a diagonal y = x)
    lx = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)]
    p = pp.de_poligono(lx)
    assert p.area == pytest.approx(7.0)
    assert (p.xg, p.yg) == pytest.approx((9.5 / 7, 9.5 / 7))
    assert p.ix == pytest.approx(1 / 3 + 144 / 49 + 2.25 + 192 / 49)
    assert p.iy == pytest.approx(64 / 12 + 81 / 49 + 0.25 + 108 / 49)
    assert p.ixy == pytest.approx(-252 / 49)
    i1, i2, alfa = p.principais
    assert i1 == pytest.approx(p.ix + 252 / 49)
    assert i2 == pytest.approx(p.ix - 252 / 49)
    assert alfa == pytest.approx(45.0)
    # as duas partes somadas dão o mesmo (Steiner em `combinar`)
    junto = pp.combinar([pp.de_poligono([(0, 0), (4, 0), (4, 1), (0, 1)]),
                         pp.de_poligono([(0, 1), (1, 1), (1, 4), (0, 4)])])
    assert (junto.area, junto.xg, junto.yg, junto.ix, junto.iy, junto.ixy) == pytest.approx(
        (p.area, p.xg, p.yg, p.ix, p.iy, p.ixy))


def test_regiao_com_furo():
    # quadrado 4 × 4 menos o furo central 2 × 2: A = 16 − 4 = 12; CG (2; 2); Ix = Iy = (4·4³ − 2·2³)/12 = 20
    p = pp.de_regiao([[(0, 0), (4, 0), (4, 4), (0, 4)]], [[(1, 1), (1, 3), (3, 3), (3, 1)]])
    assert p.area == pytest.approx(12.0)
    assert (p.xg, p.yg) == pytest.approx((2.0, 2.0))
    assert p.ix == pytest.approx(20.0)
    assert p.iy == pytest.approx(20.0)


def test_retangulo_girado_tem_eixo_principal_no_angulo_do_giro():
    # retângulo 4 × 1 girado de 30°: I1 = 4³·1/12 = 5,3333 (eixo maior? não: em torno do eixo ao longo do lado de
    # 4 m a inércia é 4·1³/12 = 0,3333; em torno do eixo perpendicular, 1·4³/12 = 5,3333). O eixo de I1 é o
    # perpendicular ao lado de 4 m: 30° + 90° = 120°, que no intervalo (−90°, 90°] é −60°
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    pts = [(x * c - y * s, x * s + y * c) for x, y in [(0, 0), (4, 0), (4, 1), (0, 1)]]
    i1, i2, alfa = pp.de_poligono(pts).principais
    assert i1 == pytest.approx(64 / 12)
    assert i2 == pytest.approx(4 / 12)
    assert alfa == pytest.approx(-60.0)


def test_poucos_pontos_ou_sem_area_recusa():
    with pytest.raises(ValueError):
        pp.de_poligono([(0, 0), (1, 0)])
    with pytest.raises(ValueError):
        pp.de_poligono([(0, 0), (1, 0), (2, 0)])
