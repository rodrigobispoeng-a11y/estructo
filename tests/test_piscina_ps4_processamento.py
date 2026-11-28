"""PS.4: o cálculo da piscina do modelo e o mapa de tensões no solo.

Oráculos à mão (piscina de `test_piscina_ps3_modelo._edificio`: interior 4,0 × 2,0 m, água 1,20 m, laje 4,4 × 2,4 m):
- equilíbrio do mapa: só a água interna (caso AGUA) dá Σσ·A = γw·4,0·2,0·1,20 = 10·9,6 = 96 kN no solo;
- σ média da água na base = 96/(4,4·2,4) = 9,09 kPa; com σadm = 5 kPa a verificação acusa, com 150 passa;
- sem lençol a flutuação não se aplica (FS infinito, atende).
"""
import math
import sys

import pytest

from estructo.piscinas import analise as an
from estructo.piscinas import processamento as pp

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio


@pytest.fixture(scope="module")
def calc():
    e, pav, pis = _edificio()
    return pp.calcular(None, e, pav, pis)


def test_mapa_da_agua_em_equilibrio_a_mao(calc):
    agua = an.Combinacao("só água", "ELS-CAR", {"AGUA": 1.0})
    mapa = calc.mapa_solo(agua)
    total = sum(s * calc.area(k) for k, (_p, s) in zip(calc.elementos_da_base(), mapa))
    assert total == pytest.approx(96.0, rel=1e-6)
    area = sum(calc.area(k) for k in calc.elementos_da_base())
    assert area == pytest.approx(4.4 * 2.4, rel=1e-9)
    assert total / area == pytest.approx(9.0909, abs=1e-3)


def test_verificacoes_e_sigma_admissivel(calc):
    v = {x.item: x for x in calc.verificacoes()}
    assert v["Tensão no solo (máxima, característica)"].atende            # σadm = 150 kPa
    assert v["Flutuação (vazia, NA máximo)"].atende and math.isinf(calc.flutuacao.fs)
    smax, cmax, _smin, _cmin = calc.pico_solo()
    assert smax > 9.09 and cmax.startswith("Cheia")
    calc.tensao_admissivel = 5.0
    try:
        assert not {x.item: x for x in calc.verificacoes()}["Tensão no solo (máxima, característica)"].atende
    finally:
        calc.tensao_admissivel = 150.0
