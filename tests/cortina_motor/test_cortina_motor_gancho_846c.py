"""Item 8.46c: o gancho do estribo não pode cair em barra longitudinal nem em ramo do outro estribo: aviso na verificação, e o pré-dimensionamento evita esses arranjos.

ORÁCULO à mão, b 0,80, c 0,05, Øt 8, 5 Ø16 no topo, 4 ramos: eixos x0 = 0,054; st = 0,6920/3 = 0,2307; largura de cada estribo = 0,4613: o 1º vai de 0,054 a 0,5153, o 2º, de 0,2847 a 0,746. Barras: 0,066; 0,2967; 0,4; 0,5033; 0,734.
No 1º estribo, o maior vão é 0,066 a 0,2967 (centro 0,1813), pernas em 0,1813 ± 0,008: 0,1893 e 0,1733. Folga à barra de 0,2967: 0,2967 − 0,1893 − (0,016 + 0,008)/2 = 0,0953; ao ramo do 2º estribo em 0,2847: 0,2847 − 0,1893 − 0,008 = 0,0873.
Por simetria, o 2º estribo dá o mesmo: folga = 0,0873.

Conflito à mão: b 0,30, c 0,05, Øt 16, 3 Ø20, 2 ramos: barras em 0,076, 0,15 e 0,224. Sem vão com reta para as dobras, o gancho vai ao centro, 0,15; pernas em 0,15 ± 0,016. Folga à barra central: 0,016 − (0,020 + 0,016)/2 = −0,002: bate.
"""
import pytest

from estructo.fundacoes.cortinas.motor import ancoragem as A
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import detalhamento as DC
from estructo.fundacoes.cortinas.motor.cortina import predimensionamento as PD
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG


def _rr(pt, fyk=500.):
    return VG.raio_gancho(pt, fyk)


def test_folga_a_mao_com_4_ramos():
    assert VG.folga_gancho(.8, .05, 8., 5, 16., 4, _rr(8.)) == pytest.approx(.0873, abs=2e-4)


def test_conflito_a_mao():
    assert VG.folga_gancho(.3, .05, 16., 3, 20., 2, _rr(16.)) == pytest.approx(-.002, abs=1e-4)


def test_mesma_posicao_do_detalhamento():
    # a verificação tem de olhar o gancho que o detalhamento desenha
    p = P.example()
    S.trocar_tipologia(p['segments'][0], 'CORTINA', predimensionar_cortina=False)
    p = P.validate(p)
    pos = next(x for x in DC.detalhar_trecho(p, 0)['posicoes'] if x['papel'] == 'viga_estribo')
    perfil = pos['colocacao']['perfil']
    xa = perfil[0][0]
    v = p['segments'][0]['cortina']['viga']
    xc = VG.x_gancho(.054, .054 + VG.largura_estribo(v['b'], v['cobrimento'], 8., 4), VG.posicoes_barras(v['b'], v['cobrimento'], 8., 5, 16., 4), .016, _rr(8.))
    assert xa == pytest.approx(xc + .008, abs=1e-9)


def _viga(n, phi, b=.3, pt=16., ramos=2):
    bar = dict(n=n, diameter=phi)
    return VG.verificar_viga(b, .75, .2, bar, bar, dict(diameter=pt, spacing=.1, ramos=ramos), dict(n=0, diameter=12.5), dict(n=8, diameter=16., espiral=dict(diameter=10., passo=.175), cobrimento=.045),
                             30., 500., 1.4, 1.15, .05, 'II')


def test_aviso_na_verificacao():
    assert any('gancho do estribo' in a for a in _viga(3, 20.)['avisos'])
    assert not any('gancho do estribo' in a for a in _viga(2, 20.)['avisos'])


def test_predimensionamento_evita_o_conflito():
    # b 0,30, Øt 16: Ø20 com 3 barras bate; a escolha com As ≥ mínimo fica de fora
    m = PD._barras_face(3 * VG.area_barras(1, 20.) - 1e-9, .3, .05, 16., 2, 2, fyk=500.)
    assert m is None or VG.folga_gancho(.3, .05, 16., m['n'], m['diameter'], 2, _rr(16.)) >= -1e-9


def test_predimensionamento_padrao_nao_gera_conflito():
    p = P.example()
    S.trocar_tipologia(p['segments'][0], 'CORTINA', predimensionar_cortina=True)
    v = P.validate(p)['segments'][0]['cortina']['viga']
    bar, es = v['long_sup'], v['estribo']
    assert VG.folga_gancho(v['b'], v['cobrimento'], es['diameter'], bar['n'], bar['diameter'], es['ramos'], _rr(es['diameter'])) >= 0.


def test_raio_e_o_do_detalhamento():
    pt, fyk = 8., 500.
    assert _rr(pt, fyk) == pytest.approx((A.pino_estribo(pt, fyk) or A.pino_dobramento(pt, fyk) or 8. * pt / 1000.) / 2. + pt / 2000.)
