"""Item 8.47b: tirante só trabalha à tração. Com força negativa, ele sai da fase e a conta se repete; volta se a força passar a ser positiva.

ORÁCULO à mão: viga biapoiada L 6, EI 10 000, carga uniforme w, tirante no meio com rigidez K e pré-carga P0, R = P0 + K·y (y > 0 para a escavação).
δ0 = 5·w·L⁴/(384·EI); flexibilidade no meio c = L³/(48·EI) = 4,5·10⁻⁴ m/kN (Timoshenko). Com o tirante ativo: y = (δ0 − P0·c)/(1 + K·c).
w = −10 (para o lado contido), P0 = 0, K = 2000: δ0 = −0,016875; o modelo linear daria y = −0,0089 e R < 0. Sem o tirante: y = δ0, R = 0, M no meio = w·L²/8 = 45 em módulo.
w = −10, P0 = 200, K = 2000: y = (−0,016875 − 0,09)/1,9 = −0,05625; R = 200 − 112,5 = 87,5 > 0: fica ativo.
w = +10, P0 = 0, K = 2000: y = 0,016875/1,9 = 0,0088816; R = 17,763.
"""
import pytest

from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

L, EI = 6., 1e4
K = 2000.


def _p(w):
    return Diagrama(((0., L, float(w), float(w)),))


def _k():
    return Diagrama.nulo(0., L)


def _viga(w, P0=0., tipo='tirante'):
    return AP.viga_molas_apoios(L, EI, _p(w), _k(), apoios=[dict(z=0., tipo='laje'), dict(z=3., tipo=tipo, rigidez=K, pre_carga=P0), dict(z=L, tipo='laje')], n=600)


def _meio(r, chave='y'):
    return r[chave][min(range(len(r['z'])), key=lambda i: abs(r['z'][i] - 3.))]


def test_afrouxa_e_sai():
    r = _viga(-10.)
    assert r['convergiu'] and r['apoios'][1]['R'] == 0. and r['apoios'][1]['frouxo'] is True
    assert _meio(r) == pytest.approx(-.016875, rel=2e-3) and r['Mk'] == pytest.approx(45., rel=2e-3)


def test_lajes_seguem_a_viga_biapoiada_sem_o_tirante():
    r = _viga(-10.)
    assert r['apoios'][0]['R'] == pytest.approx(-30., rel=5e-3) and r['apoios'][2]['R'] == pytest.approx(-30., rel=5e-3)


def test_pre_carga_mantem_ativo():
    r = _viga(-10., P0=200.)
    assert not r['apoios'][1].get('frouxo')
    assert _meio(r) == pytest.approx(-.05625, rel=2e-3) and r['apoios'][1]['R'] == pytest.approx(87.5, rel=5e-3)


def test_tracionado_nao_muda():
    r = _viga(10.)
    assert not r['apoios'][1].get('frouxo') and r['apoios'][1]['R'] == pytest.approx(17.763, rel=5e-3)


def test_estronca_continua_bilateral():
    # R = K·y com a flexibilidade: y = δ0/(1 + K·c) = −0,0088816
    r = _viga(-10., tipo='estronca')
    assert r['apoios'][1]['R'] == pytest.approx(-17.763, rel=5e-3)


def test_etapas_afrouxa_depois_de_instalado():
    # 1ª etapa: w +10, sem tirante: y0 = 0,016875, tirante instala nesse y. 2ª: w = 0, com P0 = 0: sem o tirante, y = 0 < y0, R < 0: sai, y = 0
    apoios = [dict(z=0., tipo='laje'), dict(z=L, tipo='laje')]
    tir = dict(z=3., tipo='tirante', rigidez=K, pre_carga=0.)
    et = [dict(p=_p(10.), k=_k(), apoios=apoios), dict(p=Diagrama.nulo(0., L), k=_k(), apoios=apoios + [tir])]
    ch = AP.viga_etapas(L, EI, et, n=600)
    r = ch['etapas'][1]
    t = next(a for a in r['apoios'] if a['tipo'] == 'tirante')
    assert ch['convergiu'] and t['frouxo'] is True and t['R'] == 0. and _meio(r) == pytest.approx(0., abs=1e-9)
    assert t['y_inst'] == pytest.approx(.016875, rel=2e-3)


def test_volta_a_trabalhar_com_a_carga_de_volta():
    # 3ª etapa: w +20: y sem tirante 0,03375; R = K·(y − y0) > 0, volta: y = (0,03375 + K·c·y0)/(1 + K·c) = (0,03375 + 0,9·0,016875)/1,9 = 0,025757
    apoios = [dict(z=0., tipo='laje'), dict(z=L, tipo='laje')]
    tir = dict(z=3., tipo='tirante', rigidez=K, pre_carga=0.)
    et = [dict(p=_p(10.), k=_k(), apoios=apoios), dict(p=Diagrama.nulo(0., L), k=_k(), apoios=apoios + [tir]), dict(p=_p(20.), k=_k(), apoios=apoios + [tir])]
    r = AP.viga_etapas(L, EI, et, n=600)['etapas'][2]
    t = next(a for a in r['apoios'] if a['tipo'] == 'tirante')
    assert not t.get('frouxo') and _meio(r) == pytest.approx(.025757, rel=2e-3)
