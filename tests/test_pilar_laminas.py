"""U.11d (D-232): lâminas do pilar retangular, em L e em U, com a origem no centroide. Oráculo à mão."""
import pytest

from estructo.pilares.contrato import EsforcoLamina
from estructo.pilares.laminas import laminas_da_secao


def test_l_no_canto_1_e_no_canto_3():
    # abas (0,6; 0,2) e (0,6; 0,2): L1 = 0..0,6 × 0..0,2 (A = 0,12, centro (0,3; 0,1)); L2 = 0..0,2 × 0,2..0,6
    # (A = 0,08, centro (0,1; 0,4)); centroide ((0,036 + 0,008)/0,2; (0,012 + 0,032)/0,2) = (0,22; 0,22)
    l1, l2 = laminas_da_secao("Em L", 0.6, 0.6, [(0.6, 0.2), (0.6, 0.2)])
    assert (l1.u0, l1.v0, l1.u1, l1.v1, l1.espessura) == pytest.approx((-0.22, -0.12, 0.38, -0.12, 0.2))
    assert (l2.u0, l2.v0, l2.u1, l2.v1, l2.espessura) == pytest.approx((-0.12, -0.02, -0.12, 0.38, 0.2))
    assert l1.area + l2.area == pytest.approx(0.20)
    # canto 3: espelho em u e em v (u → 0,6 − u, v → 0,6 − v); centroide (0,38; 0,38): L1 = 0..0,6 × 0,4..0,6,
    # eixo v = 0,5 − 0,38 = 0,12, de u = −0,38 a 0,22; L2 = 0,4..0,6 × 0..0,4, eixo u = 0,12, de v = −0,38 a 0,02
    m1, m2 = laminas_da_secao("Em L", 0.6, 0.6, [(0.6, 0.2), (0.6, 0.2)], "Canto 3")
    assert (m1.u0, m1.v0, m1.u1, m1.v1) == pytest.approx((-0.38, 0.12, 0.22, 0.12))
    assert (m2.u0, m2.v0, m2.u1, m2.v1) == pytest.approx((0.12, -0.38, 0.12, 0.02))


def test_u_e_retangular():
    # U: alma 0,6 × 0,2 (A = 0,12, v = 0,1), abas 0,15 × 0,3 (A = 0,045 cada, v = 0,35, u = 0,075 e 0,525)
    # centroide u = 0,3; v = (0,012 + 2·0,045·0,35)/0,21 = 0,043500/0,21 = 0,207143
    alma, esq, dir_ = laminas_da_secao("Em U", 0.6, 0.5, [(0.6, 0.2), (0.5, 0.15), (0.5, 0.15)])
    vc = 0.0435 / 0.21
    assert (alma.u0, alma.v0, alma.u1, alma.espessura) == pytest.approx((-0.3, 0.1 - vc, 0.3, 0.2))
    assert (esq.u0, esq.v0, esq.v1, esq.espessura) == pytest.approx((-0.225, 0.2 - vc, 0.5 - vc, 0.15))
    assert dir_.u0 == pytest.approx(0.225)
    (r,) = laminas_da_secao("Retangular", 0.2, 1.2)
    assert (r.u0, r.v0, r.u1, r.v1, r.espessura) == pytest.approx((0.0, -0.6, 0.0, 0.6, 0.2))
    with pytest.raises(ValueError):
        laminas_da_secao("Circular", 0.4, 0.4)


def test_esforco_lamina_valida_estacao():
    EsforcoLamina("P1", "1", "L1", "base", 0.0, "C1", N=100.0, M_plano=5.0)
    with pytest.raises(ValueError):
        EsforcoLamina("P1", "1", "L1", "meio", 0.0, "C1")


def test_laminas_do_pilar_do_modelo():
    from estructo.modelo.elementos import LancePilar, Pilar
    from estructo.pilares.laminas import laminas_do_pilar
    p = Pilar(forma="Em L", canto_abas="Canto 1")
    lc = LancePilar("pav1", b=0.6, h=0.6, abas=[(0.6, 0.2), (0.6, 0.2)])
    assert laminas_do_pilar(p, lc) == laminas_da_secao("Em L", 0.6, 0.6, [(0.6, 0.2), (0.6, 0.2)])


def test_aba_curta_segue_a_direcao_da_aba():
    # L com abas (0,6; 0,2) e (0,3; 0,2): L2 = 0..0,2 × 0,2..0,3 (0,2 × 0,1) corre em v, espessura 0,2, embora seja
    # mais curta que a espessura (revisor do U.11d1)
    _, l2 = laminas_da_secao("Em L", 0.6, 0.3, [(0.6, 0.2), (0.3, 0.2)])
    assert l2.u0 == pytest.approx(l2.u1) and l2.espessura == pytest.approx(0.2)
    assert l2.comprimento == pytest.approx(0.1)
