"""Item 8.47e: ficha com tirantes. Uma linha: apoio livre (free earth support; Das, cap. 9; Padfield & Mair, CIRIA 104). Várias: menor ficha, em passos de 5 cm, com passivo mobilizado ≤ disponível/Fp em todas as fases, pela viga. Adota-se a maior, com as fases em balanço.

ORÁCULO à mão: H 6, tirante a z = 1, γ 18, φ' 30°, sem c', sem água, sem sobrecarga, Ka = 1/3, Kp = 3, Fp 1,5 (Kp/Fp = 2). Pressão líquida: 6·z até 6; abaixo, 6·z − 36·(z − 6) = 216 − 30·z.
ΣM no tirante: ∫₀⁶ 6z·(z − 1) dz = 324; ∫₆^zp (216 − 30z)(z − 1) dz = [−10z³ + 123z² − 216z]₆^zp, com 972 em z = 6. 324 + F(zp) − 972 = 0: F(zp) = 648: zp = 9,175 m.
ΣH: ∫₀⁶ 6z = 108; ∫₆^9,175 (216 − 30z) = 685,8 − 722,7 = −36,9: T_h = 71,1 kN/m.
"""
import pytest

from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import secao as S
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
from test_cortina_motor_linhas_847a import L1


def _proj(linhas, fases, H=6., **cc):
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['cortina'].update(H=H, tipo='JUSTAPOSTA', D=.6, s=.6, linhas_tirante=linhas)
    if fases:
        s['cortina']['fases'] = fases
    s['soil'].update(q=0., c=0., phi=30., gamma=18., delta=0.)
    s['criteria']['cortina'].update(delta_passivo='rankine', Fp=1.5, **cc)
    p['segments'] = [s]
    return P.validate(p)


UMA = [dict(L1, z=1., alpha=0.)]
FASES = [dict(nome='a', final=False, cota_escavacao=1.5), dict(nome='b', final=False, cota_escavacao=1.5, apoios=[dict(tipo='tirante', linha=1)]),
         dict(nome='c', final=True, apoios=[dict(tipo='tirante', linha=1)])]


def test_apoio_livre_a_mao():
    pc = PR.pressoes_trecho(_proj(UMA, FASES)['segments'][0], z_max=24.)
    r = TI.apoio_livre(pc, 1., 1.5)
    assert r['z_pe'] == pytest.approx(9.175, abs=.005) and r['T_h'] == pytest.approx(71.1, abs=.2)


def test_sem_momento_nao_ha_pe():
    # tirante abaixo da resultante: a pressão acima do fundo não gira a parede para a escavação
    pc = PR.pressoes_trecho(_proj(UMA, FASES)['segments'][0], z_max=24.)
    assert TI.apoio_livre(pc, 5.9, 1.5)['z_pe'] is None


def test_trecho_adota_o_apoio_livre():
    p = _proj(UMA, FASES)
    r = V.pe_tirantes(p['segments'][0], s=.6)
    assert r['z_pe'] == pytest.approx(9.175, abs=.01) and r['metodo'] == 'apoio livre' and r['fase'] == 'c'
    an = V.analisar_cortina(p, 0)
    final = next(e for e in an['resumo']['fases'] if e['nome'] == 'c')
    assert final['z_pe'] == pytest.approx(9.175, abs=.01)


def test_balanco_mais_fundo_governa():
    # fase em balanço com escavação de 5 m: H 5, livre, exige mais que 3,175 m abaixo de 6
    fases = [dict(nome='a', final=False, cota_escavacao=5.), dict(nome='b', final=False, cota_escavacao=5., apoios=[dict(tipo='tirante', linha=1)]),
             dict(nome='c', final=True, apoios=[dict(tipo='tirante', linha=1)])]
    an = V.analisar_cortina(_proj(UMA, fases), 0)
    assert an['resumo']['fases'][2]['z_pe'] > 9.175 + .1
    assert an['resumo']['fases'][0]['z_pe'] == pytest.approx(an['resumo']['fases'][2]['z_pe'], abs=1e-6)


def test_varias_linhas_pela_mobilizacao():
    linhas = [dict(L1, z=1., alpha=0., P0=0.), dict(L1, z=3., alpha=0., P0=0.)]
    fases = [dict(nome='a', final=False, cota_escavacao=1.5), dict(nome='b', final=False, cota_escavacao=1.5, apoios=[dict(tipo='tirante', linha=1)]),
             dict(nome='c', final=False, cota_escavacao=3.5, apoios=[dict(tipo='tirante', linha=1)]), dict(nome='d', final=False, cota_escavacao=3.5, apoios=[dict(tipo='tirante', linha=1), dict(tipo='tirante', linha=2)]),
             dict(nome='e', final=True, apoios=[dict(tipo='tirante', linha=1), dict(tipo='tirante', linha=2)])]
    seg = _proj(linhas, fases)['segments'][0]
    r = V.pe_tirantes(seg, s=.6)
    assert r['metodo'] == 'mobilização do passivo'
    z = r['z_pe']
    assert round(z / .05) == pytest.approx(z / .05, abs=1e-6)     # passos de 5 cm
    assert V._mobilizacao_atende(seg, P.fases_trecho(seg), .6, z, 1.5) and not V._mobilizacao_atende(seg, P.fases_trecho(seg), .6, z - .05, 1.5)


def test_ficha_imposta_nao_muda():
    p = _proj(UMA, FASES)
    p['segments'][0]['cortina'].update(ficha_modo='imposta', ficha=5.)
    assert V.pe_envoltoria_fases(P.validate(p), 0) is None


def test_detalhe_usa_o_mesmo_pe():
    p = _proj(UMA, FASES)
    assert V.pe_envoltoria_fases(p, 0, s=.6)['z_pe'] == pytest.approx(9.175, abs=.01)
