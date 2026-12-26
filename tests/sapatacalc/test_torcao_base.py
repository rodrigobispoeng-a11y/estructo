"""1.1.1 (item A2 da avaliação): torção Mz na interface sapata-solo.

Hu = Rd do deslizamento (NBR 6122:2022, 6.2.1.1.2); Tu = Hu·r̄, r̄ = distância média ao centro da
área efetiva; interação linear H/Hu + |Mz′|/Tu ≤ 1.
"""
import math

import pytest
from scipy import integrate

from estructo.fundacoes.sapatas.sapatacalc import analysis as an, project


def _res(p, caso):
    return next(r for r in an.analyze(p)['results'] if r['case'] == caso)


def _checks(r):
    return {c['verificacao']: c for c in r['checks']}


def _projeto(Mz, Hx=0., My=0.):
    p = project.example('Centrada')
    p['bearing'].update(c=20., phi=25.)
    p['cases'][0]['self_weight_factor'] = 1.
    p['cases'][1].update(finalidade='deslizamento', self_weight_factor=1/1.2)
    for a in p['actions']:
        if a['case'] == 'C2':
            a.update(N=600., Hx=Hx, My=My, Mz=Mz)
        else:
            a.update(Mz=Mz)
    return p


@pytest.mark.parametrize('a,b', [(1., 1.), (2., 3.), (.5, 4.)])
def test_distancia_media_do_retangulo(a, b):
    num = integrate.dblquad(lambda y, x: math.hypot(x, y), -a/2, a/2, -b/2, b/2)[0]
    assert an.distancia_media_retangulo(a, b) == pytest.approx(num/(a*b), rel=1e-7)
    # quadrado unitário: 0,38260 (metade da distância média do canto, 0,76520)
    assert an.distancia_media_retangulo(1., 1.) == pytest.approx(.382598, rel=1e-5)


def test_torcao_pura_pelo_atrito_da_base():
    p = _projeto(Mz=100.)
    r = _res(p, 'C2')
    c = _checks(r)['Torção da interface (Mz)']
    t = r['torcao']
    # N′ = 600 + 90/1,2 + reaterro; Rd = (N′·tg 25° + 2/3·20·6)/1,4, área inteira (sem excentricidade)
    res = an.resistencia_atrito(p, p['cases'][1], r['force'])
    assert res['B'] == pytest.approx(2.) and res['L'] == pytest.approx(3.)
    assert res['Rd'] == pytest.approx((res['N']*math.tan(math.radians(25)) + 2/3*20*6)/1.4)
    assert t['Tu'] == pytest.approx(res['Rd']*an.distancia_media_retangulo(2., 3.))
    assert t['util'] == pytest.approx(100/t['Tu'])
    assert c['estado'] == 'Atende'
    # a característica remete à combinação de deslizamento
    assert _checks(_res(p, 'C1'))['Torção da interface (Mz)']['estado'] == 'Não aplicável'


def test_interacao_com_horizontal_e_area_efetiva():
    p = _projeto(Mz=150., Hx=80., My=120.)
    r = _res(p, 'C2')
    t = r['torcao']
    res = an.resistencia_atrito(p, p['cases'][1], r['force'])
    ex = r['force']['My']/res['N']
    assert t['B_ef'] == pytest.approx(2 - 2*abs(ex)) and t['L_ef'] == pytest.approx(3.)
    # Hd = 80 em x aplicado no centro da base: Mz′ = Mz − ex·Hy + ey·Hx = Mz (Hy = 0, ey = 0)
    assert t['Mz_c'] == pytest.approx(r['force']['Mz'])
    assert t['util'] == pytest.approx(t['H']/res['Rd'] + abs(t['Mz_c'])/t['Tu'])
    # o Hu é o mesmo Rd do deslizamento
    assert t['Hu'] == pytest.approx(r['sliding']['Rd'])


def test_torcao_grande_nao_atende_e_sem_desl_nao_verificado():
    p = _projeto(Mz=2000.)
    assert _checks(_res(p, 'C2'))['Torção da interface (Mz)']['estado'] == 'Não atende'
    p = _projeto(Mz=50.)
    p['cases'][1].pop('finalidade')
    assert _checks(_res(p, 'C2'))['Torção da interface (Mz)']['estado'] == 'Não verificado'
