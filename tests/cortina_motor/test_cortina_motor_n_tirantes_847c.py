"""Item 8.47c: componente vertical dos tirantes no N da estaca, por seção, com o par (Md, N); também sem ela, porque nem sempre N maior é o caso pior.

ORÁCULO à mão: R_k = 100 kN por estaca, α = 15°: V = 100·tg 15° = 26,795 kN. Duas linhas, a z = 2 e z = 5: acima de 2, N_t = 0; entre 2 e 5, 26,795; abaixo de 5, 53,59.
Com MRd(N) = 100 + 0,5·N, a compressão ajuda e o caso pior é sem o tirante. Com MRd(N) = 100 − 0,5·N, atrapalha e o caso pior é com ele.
"""
from types import SimpleNamespace

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
from test_cortina_motor_linhas_847a import L1

VT = 100. * .26794919


def _seg():
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['cortina'].update(H=8.)
    p['segments'] = [s]
    return P.validate(p)['segments'][0]


def _esf(z, verticais):
    return SimpleNamespace(estaca=dict(Mk=50., Md=70., z=[z], M=[50.], z_Md=z), z_Mmax=z, verticais=verticais)


def test_compressao_ajuda_governa_sem_tirante():
    s = _seg()
    sec = SC.secao_governante(s, _esf(6., ((2., VT), (5., VT))), None, lambda N: 100. + .5 * N)
    assert sec['normal']['N_tirantes'] == 0. and sec['N'] == pytest.approx(SC.normal_peso_proprio(s, 6.)['N'])


def test_compressao_atrapalha_governa_com_tirante():
    s = _seg()
    sec = SC.secao_governante(s, _esf(6., ((2., VT), (5., VT))), None, lambda N: 200. - .5 * N)
    assert sec['normal']['N_tirantes'] == pytest.approx(2. * VT, abs=1e-6)
    assert sec['N'] == pytest.approx(SC.normal_peso_proprio(s, 6.)['N'] + 2. * VT, abs=1e-6)


def test_so_entram_as_linhas_acima_da_secao():
    s = _seg()
    sec = SC.secao_governante(s, _esf(3., ((2., VT), (5., VT))), None, lambda N: 200. - .5 * N)
    assert sec['normal']['N_tirantes'] == pytest.approx(VT, abs=1e-6)


def test_sem_tirante_nao_muda():
    s = _seg()
    sec = SC.secao_governante(s, _esf(6., ()), None, lambda N: 200. - .5 * N)
    assert sec['normal']['N_tirantes'] == 0. and sec['N'] == pytest.approx(SC.normal_peso_proprio(s, 6.)['N'])


def test_trecho_com_linha_leva_a_vertical_ate_a_flexao():
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['cortina'].update(H=8., linhas_tirante=[dict(L1)], fases=[dict(nome='a', final=False, cota_escavacao=3.), dict(nome='b', final=True, apoios=[dict(tipo='tirante', linha=1)])])
    p['segments'] = [s]
    q = P.validate(p)
    seg = q['segments'][0]
    fase = P.fases_trecho(seg)[1]
    a = AP.analise_fase(V.segmento_fase(seg, fase, z_pe=20.), .5, 20.)
    R = a['reacoes'][0]
    # V = R·tg 20° = 0,36397·R, na cota da linha
    v = a['esforcos'].verticais
    assert R['linha'] == 1 and R['Rk'] > 0. and len(v) == 1 and v[0][0] == 2.5 and v[0][1] == pytest.approx(R['Rk'] * .36397, rel=1e-3)
