"""D-2439: a concentração do CEB-70 da sapata alongada (22.6.2.2 a; Bastos, eq. 1.29/1.30) só sobre a As de flexão,
como o DIMSAP.LST do TQS (obra-padrão, S5: As Y = ρmín·Ac = 13,31 cm², sem o fator 2A/(A + W)).

Oráculo à mão (sapata 1,80 × 1,60 m, h = 0,60 m, pilar com a_p = 0,50 m na direção do lado maior):
- W = a_p + 2h = 0,50 + 1,20 = 1,70 m > lado menor 1,60 → concentração; A = 1,80 m.
- fator = 2A/(A + W) = 3,60/3,50 = 1,028571.
- Barras paralelas ao lado menor (eixo y, B > L): calc = 7,18687 cm², mínima = 0,15 %·8875 = 13,3125 cm².
- Sem o critério: As = 13,3125 × 1,028571 = 13,6929 cm². Com ele: máx(7,18687 × 1,028571 = 7,3922; 13,3125) = 13,3125.
- Flexão acima da mínima (calc 15,00): 15,00 × 1,028571 = 15,4286 nos dois casos.
"""
from types import SimpleNamespace

import pytest

from estructo.fundacoes.sapatas.sapatacalc import structure as st

FATOR = 3.60 / 3.50


def _arm(calc_cm2, minimo_cm2=13.3125):
    req = max(calc_cm2, minimo_cm2) * 1e-4
    ai = dict(req=req, calc=calc_cm2 * 1e-4, minimo=minimo_cm2 * 1e-4, phi=10.0, nota="")
    outro = dict(req=11.5125e-4, calc=5.0e-4, minimo=11.5125e-4, phi=10.0, nota="")
    return {("inferior", 1): ai, ("inferior", 0): outro}


def _conc(arm, so_calculo):
    p = SimpleNamespace(bx=0.50, by=0.30)
    st._concentracao_ceb70(arm, 1.80, 1.60, p, 0.60, 0.60, 0.05, (1.60, 1.80), so_calculo=so_calculo)
    return arm[("inferior", 1)]


def test_sem_criterio_o_fator_multiplica_a_minima():
    ai = _conc(_arm(7.18687), False)
    assert ai["req"] * 1e4 == pytest.approx(13.3125 * 1.028571, abs=1e-3)       # 13,6929
    assert ai["ceb70_fator"] == pytest.approx(1.028571, abs=1e-6)


def test_com_criterio_a_minima_fica_sem_o_fator():
    ai = _conc(_arm(7.18687), True)
    assert ai["req"] * 1e4 == pytest.approx(13.3125, abs=1e-6)
    assert "D-2439" in ai["nota"]


def test_flexao_acima_da_minima_concentra_igual():
    for so in (False, True):
        ai = _conc(_arm(15.0), so)
        assert ai["req"] * 1e4 == pytest.approx(15.0 * 1.028571, abs=1e-3)      # 15,4286


def test_flexao_concentrada_passa_da_minima():
    ai = _conc(_arm(13.0), True)                                               # 13,0 × 1,028571 = 13,3714 > 13,3125
    assert ai["req"] * 1e4 == pytest.approx(13.3714, abs=1e-3)


def test_criterio_no_catalogo_ligado():
    from estructo.criterios import POR_CHAVE
    d = POR_CHAVE["sapatas_ceb70_so_calculo"]
    assert d.padrao is True and d.tipo == "sim/não"
