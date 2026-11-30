"""Item 8.47d: verificações por linha com a envoltória das fases, NBR 5629:2018 (padrões editáveis).

ORÁCULOS à mão, linha z 2,5, α 20°, L_l 10,5, L_b 7,5, A 804 mm², f_yk 1050 MPa, D_b 0,15, q_s 200, T = 300 kN:
- aço (4.5.2.1): permanente, 0,9·1050/1,75 = 540 MPa, T_adm = 804·540/1000 = 434,16 kN; provisório, 630 MPa, 506,52 kN.
- bulbo (B.2.4.1): π·0,15·7,5·200 = 706,86 kN; permanente, 706,86/1,75 = 403,92; provisório, 471,24.
- trecho livre (B.2.7): 3,0 com rosca, 5,0 com clavetes.
- início do bulbo (5.5.1 a): L_l ≥ 3,0.
- recobrimento (4.5.3.3): sobre o centro do bulbo, 2,5 + (10,5 + 3,75)·sen 20° = 7,374 m.
- cunha: plano a 45° + φ/2 a partir do pé z 12, φ' 27°: no início do bulbo, z = 2,5 + 10,5·sen 20° = 6,091; limite x = (12 − 6,091)·tg 31,5° = 3,621; x do bulbo = 10,5·cos 20° = 9,867: fora. Com L_l 3: z 3,526, limite 5,193, x 2,819: dentro.
- ensaio (Tab. D.1): T 300: tipo A 525, tipo B 420; tipo C 450 e tipo D 360 no provisório; 90 % do escoamento: 0,9·804·1050/1000 = 759,78. T 500 permanente: 875 > 759,78, aviso.
"""
import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
from test_cortina_motor_linhas_847a import L1

BASE = dict(L1, D_b=.15, q_s=200.)
CRIT = P.new_criteria_tirantes()


def _ck(linha=BASE, T=300., z_pe=12., phi=27.):
    return TI.verificar_linha(linha, 1, T, CRIT, z_pe, phi)


def _um(cks, nome):
    return next(c for c in cks['checks'] if nome in c['verificacao'])


def test_aco_a_mao():
    assert TI.resistencia_aco(BASE, CRIT) == pytest.approx(434.16, abs=.01)
    assert TI.resistencia_aco(dict(BASE, carater='provisoria'), CRIT) == pytest.approx(506.52, abs=.01)
    assert _um(_ck(), 'aço')['estado'] == EST.ATENDE
    assert _um(_ck(T=450.), 'aço')['estado'] == EST.NAO_ATENDE


def test_bulbo_a_mao():
    assert TI.resistencia_bulbo(BASE, CRIT) == pytest.approx(403.92, abs=.01)
    assert TI.resistencia_bulbo(dict(BASE, carater='provisoria'), CRIT) == pytest.approx(471.24, abs=.01)
    assert _um(_ck(T=410.), 'arrancamento')['estado'] == EST.NAO_ATENDE
    assert _um(_ck(), 'arrancamento')['estado'] == EST.ATENDE


def test_sem_aderencia_nao_verificado():
    assert _um(_ck(dict(L1)), 'arrancamento')['estado'] == EST.NAO_VERIFICADO


@pytest.mark.parametrize('fix,L_l,estado', [('rosca', 3., EST.ATENDE), ('rosca', 2.9, EST.NAO_ATENDE), ('clavetes', 4.9, EST.NAO_ATENDE), ('clavetes', 5., EST.ATENDE)])
def test_trecho_livre(fix, L_l, estado):
    assert _um(_ck(dict(BASE, fixacao=fix, L_l=L_l)), 'Trecho livre')['estado'] == estado


def test_inicio_do_bulbo():
    assert _um(_ck(), 'Início do bulbo')['estado'] == EST.ATENDE
    assert _um(_ck(dict(BASE, L_l=2.9)), 'Início do bulbo')['estado'] == EST.NAO_ATENDE


def test_cunha_a_mao():
    c = _um(_ck(), 'cunha')
    assert c['estado'] == EST.ATENDE and c['valor'] == pytest.approx(9.867, abs=.005) and c['limite'] == pytest.approx(3.621, abs=.005)
    c = _um(_ck(dict(BASE, L_l=3.)), 'cunha')
    assert c['estado'] == EST.NAO_ATENDE and c['valor'] == pytest.approx(2.819, abs=.005) and c['limite'] == pytest.approx(5.193, abs=.005)


def test_recobrimento_avisa():
    assert TI.recobrimento(BASE) == pytest.approx(7.374, abs=.005)
    assert not any('recobrimento' in a.lower() for a in _ck()['avisos'])
    assert any('recobrimento' in a.lower() for a in _ck(dict(BASE, z=0., L_l=3., L_b=3., alpha=15.))['avisos'])


def test_ensaio_a_mao():
    assert TI.cargas_ensaio(BASE, 300.) == pytest.approx(dict(A=525., B=420.))
    assert TI.cargas_ensaio(dict(BASE, carater='provisoria'), 300.) == pytest.approx(dict(C=450., D=360.))
    assert not any('90 %' in a for a in _ck()['avisos'])
    assert any('90 %' in a for a in _ck(T=500.)['avisos'])


def test_distancia_entre_bulbos():
    assert any('bulbos' in a for a in TI.avisos_conjunto([dict(BASE, s_t=1.2)], CRIT))
    assert not any('bulbos' in a for a in TI.avisos_conjunto([BASE], CRIT))
    perto = [BASE, dict(BASE, z=2.6)]
    assert any('bulbos' in a for a in TI.avisos_conjunto(perto, CRIT))


def test_sequencia_nbr_11682():
    # níveis a 2,5 e 5,87: descer a 8 sem o de 2,5 instalado, tendo passado do nível 5,87: aviso; com 2,5 instalado, não
    linhas = [BASE, dict(BASE, z=5.87)]
    fases = [dict(nome='a', cota_escavacao=8., apoios=[dict(tipo='tirante', linha=2)])]
    assert any('8.3' in a for a in TI.avisos_sequencia(linhas, fases, 8.))
    ok = [dict(nome='a', cota_escavacao=8., apoios=[dict(tipo='tirante', linha=1)])]
    assert not TI.avisos_sequencia(linhas, ok, 8.)
    primeiro = [dict(nome='a', cota_escavacao=3., apoios=[])]
    assert not TI.avisos_sequencia(linhas, primeiro, 8.)


def test_trecho_gera_as_verificacoes():
    from estructo.fundacoes.cortinas.motor import secao as S
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as V
    p = P.example()
    p['alignment'] = dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False)
    s = p['segments'][0]
    S.trocar_tipologia(s, 'CORTINA', predimensionar_cortina=False)
    s['cortina'].update(H=8., linhas_tirante=[dict(BASE)], fases=[dict(nome='a', final=False, cota_escavacao=3.), dict(nome='b', final=True, apoios=[dict(tipo='tirante', linha=1)])])
    p['segments'] = [s]
    r = V.analisar_cortina(P.validate(p), 0)
    assert any('arrancamento' in c['verificacao'] for c in r['geotecnia']['checks'])
    aco = next(c for c in r['estrutura']['checks'] if 'aço' in c['verificacao'] and 'Tirante' in c['verificacao'])
    R = r['resumo']['fases'][1]['reacoes'][0]
    assert aco['valor'] == pytest.approx(TI.forca_tirante(BASE, R['Rk_m']), rel=1e-6) and aco['elemento'] == 'tirante'
