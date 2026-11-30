"""Ancoragem (NBR 6118:2023, 8.2.5, 9.3.2.1, 9.4.2.4, 9.4.2.5). Oráculo: conta à mão, passo a passo."""
import pytest

from estructo.concreto import ancoragem as an


def test_fck25_ca50_phi20_a_mao():
    """fct,m = 0,3·25^(2/3) = 0,3·8,5499 = 2,5650; fctk,inf = 1,7955; fctd = 1,2825; fbd = 2,25·1,2825 = 2,8856 MPa.
    fyd = 500/1,15 = 434,78; ℓb = 20/4·434,78/2,8856 = 753,4 mm (> 25φ = 500).
    ℓb,nec com As,calc/As,ef = 0,6 e α = 1: 452,0 (ℓb,mín = max(226,0; 200; 100) = 226,0)."""
    assert an.fctm(25) == pytest.approx(2.5650, abs=1e-4)
    assert an.fbd(25, 20) == pytest.approx(2.8856, abs=1e-4)
    assert an.lb(25, 20) == pytest.approx(753.4, abs=0.1)
    assert an.lb_nec(25, 20, 0.6) == pytest.approx(452.0, abs=0.1)
    assert an.lb_nec(25, 20, 0.2, alfa=0.7) == pytest.approx(0.3 * 753.4, abs=0.1)   # ℓb,mín governa


def test_coeficientes():
    """η2 = 0,7 na má aderência; η3 = (132 − 40)/100 = 0,92 com φ 40; CA-60 com η1 = 1,40 (tabela 8.2 da 2023, barra
    entalhada: o CA-60 do escritório, Eng. Rodrigo em 24/11/2026, D-572; antes 1,00, liso);
    ℓb ≥ 25φ: fck 50, CA-25, φ 10: fbd = 1,0·0,7·0,3·50^(2/3)/1,4 = 2,0359; ℓb = 2,5·217,39/2,0359 = 267,0 ≥ 250."""
    assert an.fbd(25, 20, boa_aderencia=False) == pytest.approx(0.7 * 2.8856, abs=1e-4)
    assert an.fbd(25, 40) == pytest.approx(0.92 * 2.8856, abs=1e-4)
    assert an.fbd(25, 8, "CA-60") == pytest.approx(1.4 * 1.2825, abs=1e-4)   # 1,2825 = fbd com η1 = 1
    assert an.lb(50, 10, "CA-25") == pytest.approx(267.0, abs=0.1)
    assert an.lb(90, 10) == pytest.approx(250.0)            # fck > 50: a fórmula dá menos que 25φ
    with pytest.raises(ValueError):
        an.lb_nec(25, 20, alfa=0.8)
