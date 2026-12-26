"""Item 8.47a (`docs/ESPEC-8.47-tirantes.md`): a linha de tirantes como peça: conversão para o modelo por metro, validação e geração das fases.

ORÁCULO à mão, linha 1 do Caso GEO5-A: z 2,50, livre 10,50, bulbo 7,50, α 20°, espaçamento 3,00, A 804 mm², E 205 GPa, P0 240 kN, f = 0,5.
E·A = 205·804 = 164 820 kN; L_ef = 10,50 + 3,75 = 14,25 m; cos²20° = 0,88302; K_h = 164 820/14,25·0,88302/3 = 3 404,4 kN/m por metro.
P0_h = 240·cos 20°/3 = 75,175 kN/m. Com R_h = 75,175 kN/m: T = 75,175·3/cos 20° = 240 kN; V = 240·sen 20° = 82,085 kN (Ou, Deep Excavation, cap. 7; estática).
"""
import copy
import math

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import apoios as AP
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI

L1 = dict(z=2.5, alpha=20., s_t=3., L_l=10.5, L_b=7.5, A_s=804., E_s=205., f_yk=1050., P0=240., carater='permanente', fixacao='rosca')
L2 = dict(L1, z=5.87, s_t=2., L_l=8.5, L_b=10.5, A_s=1018., P0=400.)


def _proj(linhas=(L1, L2), fases=None, H=8.):
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['cortina'].update(H=H, linhas_tirante=[dict(x) for x in linhas])
    if fases is not None:
        s['cortina']['fases'] = fases
    p['segments'] = [s]
    return p


def test_conversao_a_mao():
    assert P.rigidez_linha(L1) == pytest.approx(3404.4, abs=.5)
    assert P.pre_carga_linha(L1) == pytest.approx(75.175, abs=.01)
    assert TI.forca_tirante(L1, 75.175) == pytest.approx(240., abs=.01)
    assert TI.componente_vertical(L1, 240.) == pytest.approx(82.085, abs=.01)


def test_f_muda_o_comprimento_efetivo():
    assert P.rigidez_linha(L1, f=0.) == pytest.approx(164820. / 10.5 * math.cos(math.radians(20.)) ** 2 / 3., rel=1e-9)


def test_k_informado_vale_em_lugar_do_calculado():
    assert P.rigidez_linha(dict(L1, K=5000.)) == 5000.


def test_apoio_da_fase_vem_da_linha():
    fases = [dict(nome='a', final=False, cota_escavacao=3.), dict(nome='b', final=True, apoios=[dict(tipo='tirante', linha=1)])]
    a = P.validate(_proj(fases=fases))['segments'][0]['cortina']['fases'][1]['apoios'][0]
    assert a['cota'] == 2.5 and a['rigidez'] == pytest.approx(3404.4, abs=.5) and a['pre_carga'] == pytest.approx(75.175, abs=.01)


def test_mudar_a_linha_muda_o_apoio():
    fases = [dict(nome='b', final=True, apoios=[dict(tipo='tirante', linha=1)])]
    p = P.validate(_proj(fases=fases))
    q = copy.deepcopy(p)
    q['segments'][0]['cortina']['linhas_tirante'][0]['P0'] = 120.
    assert P.validate(q)['segments'][0]['cortina']['fases'][0]['apoios'][0]['pre_carga'] == pytest.approx(75.175 / 2., abs=.01)


@pytest.mark.parametrize('campo,valor,msg', [('z', 9., 'profundidade'), ('alpha', 90., 'inclinação'), ('s_t', 0., 's_t'), ('L_l', 0., 'L_l'), ('L_b', -1., 'L_b'), ('A_s', 0., 'A_s'),
                                             ('E_s', 0., 'E_s'), ('f_yk', 0., 'f_yk'), ('P0', -1., 'P0'), ('carater', 'x', 'provisório'), ('fixacao', 'x', 'rosca')])
def test_validacao_recusa(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        P.validate(_proj(linhas=[dict(L1, **{campo: valor})]))


def test_linha_inexistente_e_acima_do_fundo():
    with pytest.raises(ValueError, match='linha'):
        P.validate(_proj(fases=[dict(nome='b', final=True, apoios=[dict(tipo='tirante', linha=3)])]))
    with pytest.raises(ValueError, match='fundo'):
        P.validate(_proj(fases=[dict(nome='a', final=False, cota_escavacao=2., apoios=[dict(tipo='tirante', linha=1)]), dict(nome='b', final=True)]))


def test_gerar_fases_a_mao():
    # linhas a 2,50 e 5,87, folga 0,50, H 8: escava 3,00; tirante 1; escava 6,37; tirante 2; escava 8 (final)
    s = P.validate(_proj())['segments'][0]
    fs = TI.gerar_fases(s)
    assert [(f.get('cota_escavacao'), [a['linha'] for a in f['apoios']]) for f in fs] == [(3., []), (3., [1]), (6.37, [1]), (6.37, [1, 2]), (None, [1, 2])]
    assert [f['final'] for f in fs] == [False] * 4 + [True]
    s['cortina']['fases'] = fs
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    p['segments'] = [s]
    assert P.validate(p)['segments'][0]['cortina']['fases'][4]['apoios'][1]['cota'] == 5.87


def test_gerar_fases_ordena_e_limita_ao_fundo():
    s = P.validate(_proj(linhas=[L2, dict(L1, z=7.8)]))['segments'][0]
    fs = TI.gerar_fases(s)
    # 5,87 + 0,50 = 6,37; 7,80 + 0,50 passa de H: a linha 2 entra na fase final, depois de escavar até o fundo
    assert [(f.get('cota_escavacao'), [a['linha'] for a in f['apoios']]) for f in fs] == [(6.37, []), (6.37, [1]), (8., [1]), (None, [1, 2])]


def test_reacao_leva_a_linha():
    ap = AP._apoios_estaca([dict(cota=2.5, tipo='tirante', rigidez=100., pre_carga=10., linha=1)], .5)
    assert ap[0]['linha'] == 1 and ap[0]['rigidez'] == 50. and ap[0]['pre_carga'] == 5.
