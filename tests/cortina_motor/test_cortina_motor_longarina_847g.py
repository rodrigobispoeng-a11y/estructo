"""Item 8.47g: longarina por linha, com cargas pontuais T·cos α e apoios nas estacas armadas.

ORÁCULOS à mão (Süssekind, v. 2; Timoshenko): um vão, P no meio: M = P·L/4, V = P/2. Dois vãos, P no meio de cada um: M no apoio = 3·P·L/16, V = 11·P/16 junto ao apoio central.
Três vãos, P no meio: M_B = M_C = 3·P·L/20 (três momentos: 5·M = 3·P·L/4); R_A = 0,5·P − 0,15·P = 0,35·P; governa o meio do vão extremo, 0,35·P·L/2 = 0,175·P·L; V = 0,65·P junto a B.
Flexão: Md 100, bw 0,5, d 0,545, C30, CA-50: 0,425·fcd·bw·d² = 1353; x = 1,25·d·(1 − √(1 − 100/1353)) = 0,0257; As = 100/(434 783·(0,545 − 0,4·0,0257)) = 4,30 cm².
"""
import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
from test_cortina_motor_linhas_847a import L1


@pytest.mark.parametrize('n,M,Vv', [(1, .25, .5), (2, 3 / 16, 11 / 16), (3, .175, .65)])
def test_cargas_no_meio_a_mao(n, M, Vv):
    r = TI.esforcos_longarina(100., 4., 4., n, offsets=[2.])
    assert r['M'] == pytest.approx(M * 100. * 4., rel=1e-6) and r['V'] == pytest.approx(Vv * 100., rel=1e-6)


def test_envoltoria_nao_fica_abaixo_de_nenhuma_posicao():
    r = TI.esforcos_longarina(100., 4., 4., 3)
    assert r['M'] >= TI.esforcos_longarina(100., 4., 4., 3, offsets=[.5])['M'] - 1e-9


def _seg():
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['cortina'].update(H=8., linhas_tirante=[dict(L1)], fases=[dict(nome='a', final=False, cota_escavacao=3.), dict(nome='b', final=False, cota_escavacao=3., apoios=[dict(tipo='tirante', linha=1)]), dict(nome='c', final=True, apoios=[dict(tipo='tirante', linha=1)])])
    s['materials'].update(fck=30., fyk=500., gamma_c=1.4, gamma_s=1.15)
    p['segments'] = [s]
    return P.validate(p)


def test_flexao_a_mao():
    seg = _seg()['segments'][0]
    # um vão, P no meio: Md = P·L/4 = 100 com P = 100, L = 4; s_t = 4
    cks = TI.verificar_longarina(seg, dict(L1, s_t=4.), 1, 25., 4., 1, dict(nome='Longarina', b=.585, h=.5, c=.02))
    flex = cks[0]
    assert flex['estado'] == TI.ATENDE and flex['valor'] == pytest.approx(100., rel=1e-6)
    assert '4,30 cm²' in flex['detalhe']


def test_secao_padrao():
    seg = _seg()['segments'][0]
    s = TI.secao_longarina(L1, seg)
    assert s['b'] == seg['cortina']['D'] and s['h'] == .6
    assert TI.secao_longarina(dict(L1, longarina=dict(h=.8)), seg)['h'] == .8


def test_trecho_tem_longarina_abaixo_e_viga_no_topo():
    r = V.analisar_cortina(_seg(), 0)
    assert any(c['verificacao'].startswith('Longarina da linha 1') for c in r['estrutura']['checks'])
    p = _seg()
    p['segments'][0]['cortina']['linhas_tirante'][0]['z'] = .2
    r2 = V.analisar_cortina(P.validate(p), 0)
    assert any(c['verificacao'].startswith('Viga — flexão horizontal') for c in r2['estrutura']['checks'])
    assert not any(c['verificacao'].startswith('Longarina') for c in r2['estrutura']['checks'])
