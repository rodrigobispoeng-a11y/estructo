"""Sapata associada trapezoidal: plataforma envolvendo os pilares, volume, equivalência com a
retangular quando h0 = h, armadura superior só no topo plano da plataforma e o concreto simples
fora dela (NBR 6118:2026, 24.5.2). Gabaritos por contas independentes."""
# Estructo (Q.9g4): fora deste arquivo test_armadura_superior_no_topo_da_plataforma, test_exemplo_associada_trapezoidal_atende (dependem de armacao/memorial/auditoria do SapataCalc, que
# não vieram para o Estructo; o desenho da sapata é o aplicacoes/sapata.py).

import numpy as np
import pytest

from estructo.fundacoes.sapatas.sapatacalc import forma as fm
from estructo.fundacoes.sapatas.sapatacalc import rules
from estructo.fundacoes.sapatas.sapatacalc import structure as st
from estructo.fundacoes.sapatas.sapatacalc.analysis import analyze
from estructo.fundacoes.sapatas.sapatacalc.design import pilar_de
from estructo.fundacoes.sapatas.sapatacalc.project import example as _example, validate


def example(kind='Centrada'):
    # valores conferidos à mão com c = 5 cm (o padrão do programa passou a 4 cm)
    p = _example(kind)
    p['footing']['cover'] = .05
    return p



def assoc(**kw):
    p = example('Associada trapezoidal')
    p['footing'].update(kw)
    return p


def forma(p):
    return fm.forma_de(p['footing'], [pilar_de(c) for c in p['columns']])


def com_momento_negativo(rigido=True):
    """Pilares afastados, balanços curtos: momento negativo entre eles, dentro da plataforma."""
    p = assoc(B=6.4, h0=.45, folga=.3)
    for c in p['columns']:
        c['x'] = c['x']/1.5*2.4
    p['rigid_contact'] = rigido
    return p


def test_plataforma_envolve_todos_os_pilares_e_volume():
    p = assoc()
    validate(p)
    f = forma(p)
    # P1 e P2 de 0,40 m em x = ±1,5: caixa [-1,7; 1,7] × [-0,2; 0,2] mais a folga de 0,05 m
    assert (f.px0, f.px1, f.py0, f.py1) == pytest.approx((-1.75, 1.75, -.25, .25))
    bt, lt = 3.5, .5
    assert f.volume == pytest.approx(6*2*.4+.2/6*(6*2+bt*lt+(6+bt)*(2+lt)), rel=1e-12)
    n = 3000
    xs = np.linspace(-3, 3, n+1); ys = np.linspace(-1, 1, n//3+1)
    gx, gy = np.meshgrid((xs[:-1]+xs[1:])/2, (ys[:-1]+ys[1:])/2)
    assert float(f.espessura(gx, gy).sum()*(6/n)*(2/(n//3))) == pytest.approx(f.volume, rel=1e-4)


def test_plataforma_fora_da_base_e_recusada():
    p = assoc(folga=1.4)
    with pytest.raises(ValueError, match='pilares \\+ folga'):
        validate(p)


@pytest.mark.parametrize('rigido', [True, False])
def test_h0_igual_a_h_reproduz_a_associada_retangular(rigido):
    r = example('Associada'); r['rigid_contact'] = rigido
    t = assoc(h0=.6); t['rigid_contact'] = rigido
    for x, y in zip(analyze(r)['results'], analyze(t)['results']):
        cx = {c['verificacao']: c['estado'] for c in x['checks']}
        cy = {c['verificacao']: c['estado'] for c in y['checks'] if c['verificacao'] != 'Geometria da sapata trapezoidal'}
        assert cx == cy
        if x['design']:
            for k, a in x['design']['armaduras'].items():
                b = y['design']['armaduras'][k]
                assert (a['n'], a['req']) == (b['n'], pytest.approx(b['req'], rel=1e-9)), k
            assert [f['As'] for f in x['design']['faixas']] == pytest.approx([f['As'] for f in y['design']['faixas']])


def test_espessura_equivalente_na_rigidez():
    p = assoc()
    f = forma(p)
    # seção no meio do vão (x = 0): h = 0,6 m em 0,5 m, rampas até 0,4 m nas bordas de L = 2 m
    u = np.linspace(-1, 1, 200001)
    t = f.espessura(np.zeros_like(u), u)
    A = np.trapezoid(t, u); zc = np.trapezoid(t*t/2, u)/A
    I = np.trapezoid(t**3/12+t*(t/2-zc)**2, u)
    assert f.espessura_equivalente(0, 0.) == pytest.approx((12*I/2)**(1/3), rel=1e-5)
    assert .4 < f.espessura_equivalente(0, 0.) < .6
    p['materials'] = example('Associada')['materials']
    k = st.classificar_rigidez(p, 20000.)
    assert k['h_eq'] == pytest.approx(f.espessura_equivalente(0, 0.))




def test_concreto_simples_fora_da_plataforma():
    """Corte fora da plataforma com tração no topo: σct = M/W_topo contra 0,85·fctk,inf/1,68."""
    p = com_momento_negativo()
    f = forma(p)
    mat = st.dz.Materiais.de(p['materials'])
    lim = .85*rules.fctd(mat.fck, 1.2*mat.gamma_c)*1000
    assert lim == pytest.approx(.85*.7*.3*mat.fck**(2/3)/1.68*1000, rel=1e-9)
    s = 3.0                                                         # fora da plataforma (px1 = 2,9)
    W = f.modulo_topo(0, s)
    Ms = [(-.5*lim*W, s)]
    a, M, s_, nota, sp = st._corte_trapezoidal(f, 0, 'superior', Ms, .05, mat, .5, (f.py0, f.py1))
    assert a is None and sp['razao'] == pytest.approx(.5)
    Ms = [(-2*lim*W, s)]
    *_, sp = st._corte_trapezoidal(f, 0, 'superior', Ms, .05, mat, .5, (f.py0, f.py1))
    assert sp['razao'] == pytest.approx(2.)


