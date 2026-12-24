"""Faixa transversal da sapata associada com a resultante do pilar fora do terço central: o solo não traciona e a
pressão vira o triângulo de comprimento 3·(b/2 − e). Oráculos por conta à mão, com b = 1,80 m e N = 900 kN."""

import pytest

from estructo.fundacoes.sapatas.sapatacalc import detalhamento as dt
from estructo.fundacoes.sapatas.sapatacalc import structure as st
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.project import example, validate


def test_no_terco_central_vale_o_trapezio():
    # e = 0,15 ≤ 0,30: q(t) = 500 + 12·900·0,15/1,8³·t = 500 + 277,78·t; face em 0,20, balanço de 0,70 m
    # M = 500·0,70²/2 + 277,78·(0,20·0,70²/2 + 0,70³/3) = 122,5 + 13,611 + 31,759
    assert st._balanco_faixa(900., .15, 1.8, .2, .9) == pytest.approx(167.870, abs=1e-3)


def test_ponta_levantada_triangulo_a_mao():
    # e = 0,60: contato 3·(0,90 − 0,60) = 0,90 m, de t = 0 a 0,90; na borda q = 2·900/0,90 = 2.000 kN/m; na face
    # (t = 0,20) q = 444,44. Balanço de 0,70: M = 444,44·0,70²/2 + (2.000 − 444,44)·0,70²/3 = 108,889 + 254,074
    assert st._balanco_faixa(900., .6, 1.8, .2, .9) == pytest.approx(362.963, abs=1e-3)
    assert st._balanco_faixa(900., -.6, 1.8, -.2, -.9) == pytest.approx(362.963, abs=1e-3)
    # do outro lado o solo está solto
    assert st._balanco_faixa(900., .6, 1.8, -.2, -.9) == 0


@pytest.mark.parametrize("e", (0., .29, .3, .31, .6, -.75, .89))
def test_equilibrio_da_reacao(e):
    F, t = dt.resultante_linear(900., 1.8, e, -.9, .9)
    assert (F, t) == (pytest.approx(900.), pytest.approx(e, abs=1e-9))


def test_contato_curto_nao_toca_a_face():
    # e = 0,80: contato de 0,30 m, todo além da face: M = N·(e − face)
    assert st._balanco_faixa(900., .8, 1.8, .2, .9) == pytest.approx(900*.6)


def test_resultante_fora_da_largura_reprova_a_flexao():
    # P1 e P2 com excentricidades opostas de 0,6·Bt: a sapata inteira fica centrada, cada faixa não
    p = example('Associada')
    for a in p['actions']:
        a['Mx'] = (-1 if a['column'] == 'P1' else 1)*.6*p['footing']['L']*a['N']
    validate(p)
    dets = [r for r in analyze(p)['results'] if r.get('design')]
    assert dets
    for r in dets:
        flex = next(k for k in r['checks'] if k['verificacao'] == 'Flexão e armaduras')
        assert flex['estado'] == 'Não atende' and 'fora da largura' in flex['detalhe']
