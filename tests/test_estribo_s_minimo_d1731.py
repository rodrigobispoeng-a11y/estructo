"""D-1731 (calibração do detalhamento, 10/12/2026): espaçamento mínimo dos estribos de cortante e torção.

Achado na OBRA-2: com a bitola fixa de ø5, a torção levava a ø5 c/3 (V202, 19/30), espaçamento que não deixa passar a
agulha do vibrador (18.3.3.2; agulha de 45 mm, D-540); o TQS detalhou ø8 c/8. Com o mínimo de 7 cm, a bitola sobe.

Oráculo à mão (só cortante, modelo I, 17.4.2.2): bw = 20, h = 50, d = 45 cm, fck 25, Vsd = 300 kN.
- fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; Vc0 = 0,6·fctd·bw·d = 0,6·0,12825·20·45 = 69,26 kN;
- Vsw = 300 − 69,26 = 230,74 kN; Asw/s = Vsw/(0,9·d·fywd) = 230,74/(0,9·45·43,478) = 0,13104 cm²/cm (2 ramos);
- por ramo 0,06552 cm²/cm. ø5 (0,19635): s = 2,99 → c/2,5 (de 0,5 em 0,5 cm para baixo). ø6,3 (0,31172): s = 4,76 →
  c/4,5. ø8 (0,50265): s = 7,67 → c/7,5 ≥ 7. Com o mínimo de 7 cm: ø8 c/7,5. Sem ele: ø5 c/2,5.
"""
from __future__ import annotations


import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas import cortante as ct
from estructo.vigas import flexao as fx


def _cort():
    conc = fx.concreto(25.0, dm.ParametrosViga(fck=25.0).crit)
    return ct.dimensionar(20.0, 45.0, conc, 300.0, ct.MODELO_I, 45.0, 90.0, 500.0, dm.ParametrosViga(fck=25.0).crit)


def test_oraculo_da_cortante():
    c = _cort()
    assert c.vc0 == pytest.approx(0.6 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 / 10 * 20 * 45, rel=1e-3)
    assert c.asw == pytest.approx((300 - c.vc0) / (0.9 * 45 * 50 / 1.15), rel=1e-3)


def test_sem_minimo_fica_o_phi5_apertado():
    est = dm._estribos(_cort(), None, dm.ParametrosViga(fck=25.0, cobrimento=0.025), 1, [])
    assert (est.phi, est.s) == (5.0, 2.5)


def test_com_minimo_de_7_cm_sobe_para_phi8():
    avisos = []
    est = dm._estribos(_cort(), None, dm.ParametrosViga(fck=25.0, cobrimento=0.025, s_minimo_estribo=0.07), 1, avisos)
    assert (est.phi, est.s) == (8.0, 7.5)
    assert not avisos


def test_criterio_no_catalogo_com_8_cm():
    # D-2364 (20/12/2026): o padrão passou de 7 para 8 cm, o eepmin do CAD/Vigas das obras do escritório
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_estribo_s_minimo", (), "NBR 6118:2023").valor == pytest.approx(0.08)
