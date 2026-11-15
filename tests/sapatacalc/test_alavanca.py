"""Sapata de divisa com viga alavanca: gabarito do Exemplo 8 de Bastos (2019, 1.10.5), equilíbrio
da viga, NBR 6122:2022 5.7 (50 % do alívio; tração no pilar aliviado) e as regras de
detalhamento da NBR 6118:2026 usadas na viga."""
import copy
import json

import numpy as np
import pytest

from estructo.fundacoes.sapatas.sapatacalc import alavanca as av
from estructo.fundacoes.sapatas.sapatacalc import design as dz
from estructo.fundacoes.sapatas.sapatacalc import rules
from estructo.fundacoes.sapatas.sapatacalc.project import example, loads, validate

C20 = dz.Materiais(20., 500., 1.4, 1.15, 12.5, 1.)


def proj():
    return example('Viga alavanca')


def test_diagramas_do_exemplo_8_de_bastos():
    # Bastos usa f = 0 nos diagramas (borda da sapata na face do pilar) com R1 = 628,6 kN
    dg = av.Diagrama(B1=1.35, f=0., bp1=.30, N1=550., R1=628.6, x2=.15+4.)
    assert dg.p == pytest.approx(465.6, abs=.1) and dg.q == pytest.approx(1833.3, abs=.1)   # kN/m
    assert dg.V(.30) == pytest.approx(-410.3, abs=.1)
    assert dg.M(.30) == pytest.approx(-61.55, abs=.02)                                     # −6.155 kN·cm
    x, M = dg.momento_minimo()
    assert x == pytest.approx(1.181, abs=.001) and M == pytest.approx(-242.34, abs=.05)     # −24.234 kN·cm
    assert dg.M(1.35) == pytest.approx(-235.71, abs=.05)                                   # M2L
    assert dg.V(2.) == pytest.approx(78.6, abs=.05)                                        # V2L = ΔN
    v, xv = dg.cortante_sapata()
    assert (v, xv) == (pytest.approx(410.3, abs=.1), pytest.approx(.30))


def test_reacao_e_excentricidade_do_exemplo_8():
    lv = proj()['lever']
    assert av.excentricidade(lv) == pytest.approx(.50)                  # 135/2 − 2,5 − 30/2 cm
    r = av.reacoes(lv, 550., 850.)
    assert r['R1'] == pytest.approx(550*4/3.5) == pytest.approx(628.57, abs=.01)
    assert r['dN'] == pytest.approx(78.57, abs=.01)
    assert r['N2_projeto'] == pytest.approx(850-78.57/2, abs=.01)        # NBR 6122, 5.7
    assert r['N2_alivio_total'] == pytest.approx(850-78.57, abs=.01)


@pytest.mark.parametrize('f, bp1, B1, z', [(.025, .30, 1.35, 4.), (0., .2, 1.1, 3.), (.05, .5, 2., 6.5)])
def test_equilibrio_da_viga(f, bp1, B1, z):
    """M = 0 no eixo do P2 e M(x) = ∫V dx (integral numérica independente)."""
    lv = proj()['lever']
    lv.update(f=f, z=z); lv['P1']['bx'] = bp1; lv['footing1']['B'] = B1
    N1 = 700.
    R1 = av.reacoes(lv, N1, 1000.)['R1']
    dg = av.diagrama(lv, N1, R1)
    assert dg.M(av.x_p2(lv)) == pytest.approx(0., abs=1e-9)
    xs = np.linspace(0, av.x_p2(lv), 200001)
    V = np.array([dg.V(x) for x in xs])
    M = np.concatenate([[0.], np.cumsum((V[1:]+V[:-1])/2*np.diff(xs))])
    for i in (40000, 90000, 150000, 200000):
        assert M[i] == pytest.approx(dg.M(xs[i]), abs=1e-3*max(1., abs(dg.M(xs[i]))))
    x, Mm = dg.momento_minimo()
    assert Mm == pytest.approx(M.min(), rel=1e-6)


def test_armaduras_da_viga_no_exemplo_8():
    """Bastos: Md = 33.928 kN·cm, bw = 35, d = 70 → As = 12,12 cm²; VSd = 574,4 kN →
    Asw = 14,97 cm²/m (Tabela A-4, coeficientes arredondados); pele 2,63 cm² por face."""
    fl = dz.armadura_flexao(339.28, .35, .70, .75, C20)
    assert fl['As']*1e4 == pytest.approx(12.12, rel=.015) and fl['x_d'] == pytest.approx(.22, abs=.01)
    e = av.estribos(574.4, .35, .70, .04, 8., C20)
    assert e['Asw']*1e4 == pytest.approx(14.97, rel=.01)
    assert e['VRd2'] == pytest.approx(.27*(1-20/250)*20/1.4*1000*.35*.70, rel=1e-12)    # 869,4 kN
    assert e['VRd2']/857.5 - 1 == pytest.approx(.0139, abs=5e-4)   # o Bastos arredonda d e dá 857,5 kN (TST-09)
    assert e['s_max'] == pytest.approx(.30)           # VSd ≤ 0,67·VRd2: 0,6d ≤ 30 cm
    assert e['st_max'] == pytest.approx(.35)          # VSd > 0,20·VRd2: 0,6d ≤ 35 cm
    assert e['Asw_ef'] >= e['Asw']-1e-12 and e['s'] <= e['s_max']+1e-12
    pl = av.pele(.35, .75, .04, 8., 16., 8.)
    assert pl['As']*1e4 == pytest.approx(2.625) and pl['s'] <= .20
    assert av.pele(.35, .60, .04, 8., 16., 8.) is None


def test_espacamentos_de_18_3_3_2_com_cortante_alto():
    d = .70
    vrd2 = av.estribos(1., .35, d, .04, 8., C20)['VRd2']
    e = av.estribos(.8*vrd2, .35, d, .04, 10., C20)
    assert e['s_max'] == pytest.approx(min(.3*d, .20)) and e['st_max'] == pytest.approx(min(.6*d, .35))
    assert not av.estribos(1.1*vrd2, .35, d, .04, 10., C20)['ok_biela']


def test_camadas_e_altura_util():
    cam, y, ah, av_ = av.camadas_viga(10, .35, .04, 8., 16.)
    assert sum(cam) == 10 and len(cam) == 2 and ah == pytest.approx(.0228)
    a = av.armadura_viga(500., .35, .80, .04, 8., 16., C20)
    assert a['d'] < .80-.04-.008-.008+1e-12
    assert a['As_ef'] >= a['As']-1e-12


def test_sapata_do_p2_com_metade_do_alivio_e_tracao():
    p = proj()
    p2 = av.projeto_sapata2(p)
    lv = p['lever']
    for a, c in zip(p2['actions'], lv['cases']):
        r = av.reacoes(lv, c['N1'], c['N2'])
        assert a['N'] == pytest.approx(c['N2']-r['dN']/2)
    # P2 leve: o alívio total traciona a fundação → Não atende (NBR 6122, 5.7)
    lv['cases'][0]['N2'] = 60.
    res = av.analisar(p)
    c = next(k for k in res['checks'] if k['verificacao'].startswith('Alívio no P2'))
    assert c['estado'] == 'Não atende' and 'C1' in c['detalhe']


def test_sapata_de_divisa_bastos_1_10_4():
    p = proj()
    res = av.analisar(p)
    s = res['sapata1']
    lv = p['lever']
    A1, B1, bw = lv['footing1']['A'], lv['footing1']['B'], lv['beam']['bw']
    R1 = av.reacoes(lv, 770., 1190.)['R1']
    assert s['R1'] == pytest.approx(R1)
    assert s['xA'] == pytest.approx((A1-bw)/2+.15*bw)
    assert s['M'] == pytest.approx(R1/(A1*B1)*B1*s['xA']**2/2)
    assert s['rigida'] is True
    assert s['distribuicao']['As_m'] >= max(s['As_req']/B1/5, .9e-4)-1e-15
    assert s['distribuicao']['s'] <= .33+1e-12


def test_geotecnia_da_sapata_1_com_r1_e_peso_da_viga():
    p = proj()
    p1 = av.projeto_sapata1(p)
    lv = p['lever']
    s1, vg = lv['footing1'], lv['beam']
    c = lv['cases'][0]
    wv = p['footing']['concrete_weight']*vg['bw']*s1['B']*(vg['h']-s1['h'])*c['self_weight_factor']
    assert p1['actions'][0]['N'] == pytest.approx(av.reacoes(lv, c['N1'], c['N2'])['R1']+wv)
    assert p1['footing']['B'] == s1['B'] and p1['footing']['L'] == s1['A'] and p1['materials'] is None
    res = av.analisar(p)
    nomes = {k['verificacao'] for r in res['geo1']['analysis']['results'] for k in r['checks']}
    assert 'Pressão de borda × limite informado' in nomes and 'Bielas e tirantes' not in nomes


def test_exemplo_atende_no_modelo_rigido():
    p = proj()
    res = av.analisar(p)
    ruins = [(k['grupo'], k['caso'], k['verificacao']) for k in av.todas_verificacoes(res, p['lever'])
             if k['estado'] in ('Não atende', 'Não verificado')]
    # 0.7.22 (DET-5): com o trecho reto real do arranque, h − c − Øx − Øy − 3,5·Øp = 54,1 cm, o Ø 12,5 do P2
    # (ℓb,nec = 54,6 cm em C20) fica 0,5 cm curto; o Bastos usa d (> ℓb) e aprova. Todo o resto atende.
    assert ruins == [('Sapata do P2', 'C2', 'Arranque dos pilares')], ruins
    arr = next(k for k in av.todas_verificacoes(res, p['lever']) if k['verificacao'] == 'Arranque dos pilares')
    assert '54.6 cm' in arr['detalhe'] and '54.1 cm' in arr['detalhe']


def test_sem_materiais_ou_sem_combinacao_de_calculo_nao_verificado():
    p = proj(); p['materials'] = None; p['settlement'] = p['settlement']
    res = av.analisar(p)
    assert any(k['estado'] == 'Não verificado' and 'materiais' in k['detalhe'] for k in res['checks'])
    p = proj(); p['lever']['cases'] = [p['lever']['cases'][0]]
    res = av.analisar(p)
    assert any(k['estado'] == 'Não verificado' and 'combinação de cálculo' in k['detalhe'] for k in res['checks'])


@pytest.mark.parametrize('mexe, msg', [
    (lambda lv: lv['footing1'].update(B=.35), 'e1'),
    (lambda lv: lv.update(z=.4), 'z deve'),
    (lambda lv: lv['footing1'].update(h0=.9), 'h0'),
    (lambda lv: lv['beam'].update(bw=3.), 'bw'),
    (lambda lv: lv['cases'][0].update(N1=None), 'N1'),
    (lambda lv: lv['cases'][1].update(id='C1'), 'únicos'),
])
def test_validacao(mexe, msg):
    p = proj()
    mexe(p['lever'])
    with pytest.raises(ValueError, match=msg):
        validate(p)


def test_arquivo_v4_sem_viga_alavanca_abre():
    p = example()
    del p['lever']
    q = loads(json.dumps(p))
    assert q['lever'] is None


def test_predimensionamento_segue_bastos():
    p = proj()
    lv = av.predimensionar(p)
    assert lv['footing1']['B'] == pytest.approx(1.35)        # Bastos: B1 = 135 cm
    assert lv['footing1']['A'] >= 2.60-1e-9                   # Bastos: 260 cm com Kmaj; aqui com os pesos reais
    assert lv['beam']['bw'] == pytest.approx(.25)             # ap1 + 5 cm
    assert lv['footing1']['h'] >= (lv['footing1']['A']-lv['beam']['bw'])/3-1e-9
    q = copy.deepcopy(p); q['lever'] = lv
    res = av.analisar(q)
    assert not any(k['estado'] == 'Não atende' for k in av.todas_verificacoes(res, lv)), \
        [k['verificacao'] for k in av.todas_verificacoes(res, lv) if k['estado'] == 'Não atende']


def test_ancoragem_topo_com_decalagem_bastos_ex8():
    """Auditoria DET-1: força a ancorar com o diagrama deslocado de aℓ (17.4.2.2 c). Conta à mão no
    Exemplo 8 de Bastos (C2): aℓ = 0,744·558,1/(2·385,5) = 0,539 m; M(0,325 + 0,539) ≈ −287 kN·m;
    ℓb,nec ≈ 0,794·ℓb ≈ 79 cm (antes 30 cm, sem a decalagem)."""
    from estructo.fundacoes.sapatas.sapatacalc import alavanca as av
    p = example('Viga alavanca')
    res = av.analisar(p)
    a = res['viga']['ancoragem_topo']
    assert .5*res['viga']['d'] <= a['a_l'] <= res['viga']['d']+1e-12
    assert a['M_face'] == pytest.approx(287.2, rel=.03)
    assert a['lb_nec'] == pytest.approx(.794, rel=.04)
