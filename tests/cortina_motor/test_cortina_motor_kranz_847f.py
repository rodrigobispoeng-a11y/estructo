"""Item 8.47f: estabilidade interna do tirante (Kranz), uma linha, e FS mínimo da Tabela 3 da NBR 11682:2009.

ORÁCULO externo, Caso GEO5-A, etapa 2 (memorial): linha z 2,50, livre 10,50, bulbo 7,50, α 20°, espaçamento 3,00, q 20, fundo 3,30, pé teórico 0,75 abaixo (z 4,05), E_A = 43,34 kN/m com δ 13,81°.
Plano do pé ao centro do bulbo: x = 14,25·cos 20° = 13,391; z = 2,5 + 14,25·sen 20° = 7,374; θ = atg((7,374 − 4,05)/13,391) = 13,94°. Memorial: G 1531,76; C 137,97; E_A1 135,11 (δ1 27,15°); Q 1605,81; F 1179,13 kN/m; FKmáx 3537,38 kN; FS 14,74 com T = 240.
Conferido à mão com o polígono: x: 1605,81·sen 40,94° + 137,97·cos 13,94° − 135,11·cos 27,15° + 43,34·cos 13,81° = 1108,2 = F·cos 20°, F = 1179,3.

ORÁCULO à mão, solo homogêneo sem água e sem c': γ 18, φ' 30°, q 0, parede até o pé z = 4, bulbo com centro em x = 10, z = 4 (θ = 0), α 0, E_A = 30 com δ 0. G = 18·4·10 = 720; E_A1 = ½·18·16·(1/3) = 48 (δ1 = 0).
Vertical: Q·cos 30° = 720, Q = 831,4. Horizontal: F = Q·sen 30° − 48 + 30 = 415,7 − 18 = 397,7 kN/m.
"""
import math

import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI

CAM_A = [dict(thickness=1., gamma=19., gamma_sat=None, phi=30., c=0.), dict(thickness=6., gamma=16., gamma_sat=None, phi=27., c=10.), dict(thickness=5., gamma=17.5, gamma_sat=None, phi=27., c=15.),
         dict(thickness=2., gamma=18., gamma_sat=None, phi=28., c=20.), dict(thickness=30., gamma=18., gamma_sat=None, phi=28., c=20.)]
L_A = dict(z=2.5, alpha=20., s_t=3., L_l=10.5, L_b=7.5)


def test_memorial_geo5a_etapa2():
    r = TI.kranz(L_A, CAM_A, 20., 4.05, 43.34, 13.81, T=240.)
    assert math.degrees(r['theta']) == pytest.approx(13.94, abs=.02)
    assert r['G'] == pytest.approx(1531.76, rel=.01)
    # C: o plano cruza c' 10 até z = 7 e c' 15 abaixo: (7 − 4,05)/sen θ·10 + (7,374 − 7)/sen θ·15 = 122,5 + 23,3 = 145,7. O memorial dá 137,97, c' 10 no plano inteiro: diferença de 5,6 % registrada, sem ajuste
    assert r['C'] == pytest.approx(145.7, rel=.005)
    assert r['EA1'] == pytest.approx(135.11, rel=.04)
    assert r['F'] == pytest.approx(1179.13, rel=.01)
    assert r['F_max'] == pytest.approx(3537.38, rel=.01) and r['FS'] == pytest.approx(14.74, rel=.01)


def test_plano_horizontal_a_mao():
    # head a z = 4, α = 0: centro x = 10, z = 4, θ = 0, parede até o pé z = 4
    r = TI.kranz(dict(z=4., alpha=0., s_t=1., L_l=8., L_b=4.), [dict(thickness=30., gamma=18., gamma_sat=None, phi=30., c=0.)], 0., 4., 30., 0., T=100., delta1=0.)
    assert r['theta'] == pytest.approx(0., abs=1e-9) and r['G'] == pytest.approx(720., rel=1e-3) and r['EA1'] == pytest.approx(48., rel=1e-3)
    assert r['F'] == pytest.approx(397.7, abs=.5) and r['FS'] == pytest.approx(3.977, abs=.005)


def test_agua_a_mao():
    # o mesmo, NA no topo, γsat 20: G = 20·4·10 = 800; E_A1 com γ' 10: ½·10·16/3 = 26,67; U1 = U0 = ½·10·16 = 80 (se anulam); U no plano = 40·10 = 400, normal
    # Q·cos 30° = 800 − 400: Q = 461,9; Q·sen 30° = 230,9; F = 230,9 − 26,67 + 30 = 234,3
    r = TI.kranz(dict(z=4., alpha=0., s_t=1., L_l=8., L_b=4.), [dict(thickness=30., gamma=18., gamma_sat=20., phi=30., c=0.)], 0., 4., 30., 0., T=100., z_w=0., delta1=0.)
    assert r['F'] == pytest.approx(234.3, abs=.5)


@pytest.mark.parametrize('vidas,danos,fs', [('alto', 'alto', 1.5), ('medio', 'alto', 1.5), ('baixo', 'alto', 1.4), ('alto', 'medio', 1.5), ('medio', 'medio', 1.4), ('baixo', 'medio', 1.3),
                                            ('alto', 'baixo', 1.4), ('medio', 'baixo', 1.3), ('baixo', 'baixo', 1.2)])
def test_tabela_3(vidas, danos, fs):
    assert P.fs_minimo_talude(vidas, danos) == fs


def test_majoracao_e_provisoria():
    assert P.fs_minimo_talude('medio', 'medio', True) == pytest.approx(1.54)
    assert P.new_criteria_cortina()['talude'] == dict(nivel_vidas='medio', nivel_danos='medio', variabilidade=False, fs_provisoria_tirantes=1.2)
    crit = P.new_criteria_cortina()['talude']
    assert TI.fs_kranz_exigido(dict(carater='permanente'), crit) == 1.4 and TI.fs_kranz_exigido(dict(carater='provisoria'), crit) == 1.2


def test_nivel_invalido():
    p = P.example()
    p['segments'][0]['criteria']['cortina'] = dict(P.new_criteria_cortina(), talude=dict(P.new_criteria_cortina()['talude'], nivel_vidas='x'))
    with pytest.raises(ValueError, match='nível'):
        P.validate(p)


def test_verificacao_no_trecho():
    from estructo.fundacoes.cortinas.motor import secao as S
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
    from test_cortina_motor_linhas_847a import L1
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['cortina'].update(H=8., linhas_tirante=[dict(L1)], fases=[dict(nome='a', final=False, cota_escavacao=3.), dict(nome='b', final=False, cota_escavacao=3., apoios=[dict(tipo='tirante', linha=1)]), dict(nome='c', final=True, apoios=[dict(tipo='tirante', linha=1)])])
    p['segments'] = [s]
    r = V.analisar_cortina(P.validate(p), 0)
    c = next(k for k in r['geotecnia']['checks'] if 'Kranz' in k['verificacao'])
    assert c['limite'] == 1.4 and c['valor'] > 0. and 'fase' in c['detalhe']
