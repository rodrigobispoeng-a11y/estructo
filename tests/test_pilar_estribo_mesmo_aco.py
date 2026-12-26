"""A9 do CT-D4 (06/12/2026): estribo φ5 CA-60 com longitudinal φ22 CA-50 (φt < φℓ/4) no P7/P9 lance 3.

NBR 6118:2023, 18.4.3: φt ≥ máx(5 mm; φℓ/4); a alternativa φt < φℓ/4 com s ≤ 90 000·(φt²/φℓ)·(1/fyk) exige o mesmo
tipo de aço nas duas armaduras. O φ5 só existe em CA-60 (NBR 7480): com longitudinal CA-50 a alternativa não vale.
Oráculo à mão:
- φℓ = 22 mm: φℓ/4 = 5,5 mm > 5 → φ5 CA-60 recusado; o menor estribo comercial ≥ 5,5 é o φ6,3 (CA-50);
- φℓ = 20 mm: φℓ/4 = 5,0 → φ5 atende sem a alternativa (nada muda);
- mesmo aço declarado (φ5 com longitudinal CA-60 hipotética no cálculo da alternativa): s ≤ 90 000·5²/22/500 =
  204,5 mm → s = mín(200; menor dimensão; 12·22 = 264; 204,5) = 200 mm numa seção de 30 cm.
"""
import pytest

from estructo.pilares import transversal as tr


def test_phi5_ca60_com_phi22_ca50_recusado():
    with pytest.raises(ValueError, match="mesmo tipo de aço"):
        tr.estribo_18_4_3(22.0, 0.30, phi_t_mm=5.0)
    m = tr.estribo_18_4_3(22.0, 0.30, phi_t_mm=6.3)
    assert m.phi_t_min == pytest.approx(5.5) and m.s_max == pytest.approx(200.0)


def test_phi5_com_phi20_atende_sem_alternativa():
    m = tr.estribo_18_4_3(20.0, 0.30, phi_t_mm=5.0)
    assert m.phi_t_min == pytest.approx(5.0) and m.s_max == pytest.approx(200.0)


def test_alternativa_so_com_mesmo_aco_declarado():
    m = tr.estribo_18_4_3(22.0, 0.30, phi_t_mm=5.0, mesmo_aco=True)
    assert 90_000.0 * 25.0 / 22.0 / 500.0 == pytest.approx(204.545, abs=1e-3)
    assert m.s_max == pytest.approx(200.0) and "90 000" in m.porque


def test_estribo_do_lance_escolhe_phi_6_3_com_phi22():
    # sem cortante relevante: o mínimo da 18.4.3 governa; φ5 fica entre as recusadas pelo aço
    from estructo.pilares.transversal import aco_do_estribo
    assert (aco_do_estribo(5.0), aco_do_estribo(6.3)) == ("CA-60", "CA-50")
    sol = [_sol()]
    r = tr.estribo_do_lance(sol, b=0.30, h=0.60, phi_l=22.0, cobrimento=0.03, fck=30.0)
    assert r.phi_t == pytest.approx(6.3)
    assert any(abs(p - 5.0) < 1e-9 and "mesmo tipo de aço" in m for p, m in r.recusadas)


def _sol():
    return tr.SolicitacaoTransversal("C1", n=500.0, vx=0.0, vy=0.0, t=0.0, mx_max=0.0, my_max=0.0)
