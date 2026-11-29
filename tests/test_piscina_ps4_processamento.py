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


def test_mapa_de_esforcos_da_parede_a_mao(calc):
    """PA1.1 (lado de 4,2 m da linha média, de −0,125 a 1,20 m): área no plano = 4,2·1,325 = 5,565 m²; os valores são
    os da combinação na grandeza pedida."""
    m = calc.resultado.malha
    k = next(i for i, s in enumerate(m.superficies) if s.nome == "PA1.1")
    comb = calc.combinacao("Cheia sem reaterro", "ELU")
    mapa = calc.mapa_esforcos(k, comb, "mb")
    area = 0.0
    for pol, _v in mapa:
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pol
        area += 0.5 * abs((x2 - x0) * (y3 - y1) - (y2 - y0) * (x3 - x1))
    assert area == pytest.approx(4.2 * 1.325, rel=1e-9)
    el = calc.resultado.combinar(comb).elementos
    ks = [i for i in range(len(m.cascas)) if m.superficie[i] == k]
    assert [v for _p, v in mapa] == pytest.approx([float(el[i, 1]) for i in ks])
    assert min(p[1] for pol, _v in mapa for p in pol) == pytest.approx(0.0)


def test_memoria_tem_dados_combinacoes_e_armaduras(calc):
    linhas = pp.memoria(calc)
    texto = "\n".join(linhas)
    assert linhas[0] == "PISCINA PIS1"
    assert "K0 = 1 − sen φ' = 0,500" in texto                    # φ' = 30°: 1 − 0,5 (Jaky)
    assert sum(1 for x in linhas if x.startswith(("ELU ", "ELS-CAR ", "ELS-FREQ "))) == len(calc.resultado.combinacoes)
    assert sum(1 for x in linhas if " → " in x) == len(calc.dimensionamento.armaduras)
