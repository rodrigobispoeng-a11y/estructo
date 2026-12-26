"""D-570 e D-571 (revisão de otimização de 23/11/2026): fct,m acima de C50 pela NBR 6118:2023 (8.2.5) na protensão
e na laje treliçada.

Oráculo à mão, NBR 6118:2023 8.2.5:
- fck ≤ 50: fct,m = 0,3·fck^(2/3); fck = 30 → 0,3·9,654894 = 2,896468 MPa;
- fck > 50: fct,m = 2,12·ln[1 + 0,1·(fck + 8)]; fck = 60 → 2,12·ln(7,8) = 2,12·2,054124 = 4,354743 MPa
  (a fórmula de 2014, 2,12·ln(1 + 0,11·fck), daria 2,12·ln(7,6) = 4,298 MPa);
- fctd = 0,7·fct,m/γc, γc = 1,4: fck = 60 → 0,5·4,354743 = 2,177371 MPa; fck = 30 → 0,5·2,896468 = 1,448234 MPa
  (o 0,3·60^(2/3) antigo daria 0,5·4,598 = 2,299 MPa).
"""
import pytest

from estructo.lajes import trelicada as tr
from estructo.protensao.vigacalc import protensao_calculo as pc


def test_d570_protensao_fctm_acima_de_c50_pela_2023():
    assert pc.fctm(60.0) == pytest.approx(4.354743, abs=1e-5)
    assert pc.fctm(30.0) == pytest.approx(2.896468, abs=1e-5)         # abaixo de C50 nada muda


def test_d571_trelicada_fctd_acima_de_c50():
    assert tr.fctd(60.0) == pytest.approx(2.177371, abs=1e-5)
    assert tr.fctd(30.0) == pytest.approx(1.448234, abs=1e-5)
