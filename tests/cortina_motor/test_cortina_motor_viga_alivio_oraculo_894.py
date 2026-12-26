"""Item 8.94: contribuição da viga de coroamento (cortina) — rigidez da viga como mola e esforços da viga.

ORÁCULO MANUAL INDEPENDENTE (contas à mão abaixo, sem importar o app para os alvos; valores do coordenador em 14/11/2026):
viga b 0,60 × h 0,70, C25, αE = 0,7:
  Eci = αE·5 600·√fck = 0,7·5 600·5 = 19 600 MPa (NBR 6118:2026, 8.2.8)
  αi  = 0,8 + 0,2·25/80 = 0,8625 → Ecs = 0,8625·19 600 = 16 905 MPa
  Ib  = h·b³/12 = 0,70·0,60³/12 = 0,0126 m⁴ (flexão no plano horizontal: a "altura" é b)
  EI  = 0,5·16 905 000·0,0126 = 106 501,5 kN·m²
  K biapoiada = 384·EI/(5·L⁴) (flecha 5qL⁴/384EI); K engastada = 384·EI/L⁴ (flecha qL⁴/384EI) — Timoshenko, Strength of Materials:
    L 6 m:  6 311,2 / 31 556,0 kN/m/m;  L 10 m: 817,9 / 4 089,7;  L 15 m: 161,6 / 807,8
Esforços com q_d = 20 kN/m, L = 10 m:
  biapoiada M_vão = qL²/8 = 250,0; M_apoio = 0; V = qL/2 = 100,0
  engastada M_apoio = qL²/12 = 166,7; M_vão = qL²/24 = 83,3; V = 100,0
Tolerância 0,1 %.
"""
import pytest

from estructo.fundacoes.cortinas.motor.cortina import viga_alivio as VA

TOL = 1e-3

ALVO_K = {(6., 'biapoiada'): 6311.2, (6., 'engastada'): 31556.0,
          (10., 'biapoiada'): 817.9, (10., 'engastada'): 4089.7,
          (15., 'biapoiada'): 161.6, (15., 'engastada'): 807.8}


@pytest.mark.parametrize('L,vinculo', list(ALVO_K))
def test_rigidez_viga_oraculo(L, vinculo):
    r = VA.rigidez_viga(b=.60, h=.70, fck=25., alpha_E=.7, fator=.5, L=L, vinculo=vinculo)
    assert r['Eci'] == pytest.approx(19600., rel=TOL)
    assert r['alpha_i'] == pytest.approx(.8625, rel=TOL)
    assert r['Ecs'] == pytest.approx(16905., rel=TOL)
    assert r['Ib'] == pytest.approx(.0126, rel=TOL)
    assert r['EI'] == pytest.approx(106501.5, rel=TOL)
    assert r['K'] == pytest.approx(ALVO_K[(L, vinculo)], rel=TOL)


def test_esforcos_biapoiada_oraculo():
    e = VA.esforcos_viga(20., 10., 'biapoiada')
    assert e['M_vao'] == pytest.approx(250.0, rel=TOL)
    assert e['M_apoio'] == pytest.approx(0., abs=1e-9)
    assert e['V'] == pytest.approx(100.0, rel=TOL)
    assert e['M'] == pytest.approx(250.0, rel=TOL)


def test_esforcos_engastada_oraculo():
    e = VA.esforcos_viga(20., 10., 'engastada')
    assert e['M_apoio'] == pytest.approx(166.7, rel=TOL)
    assert e['M_vao'] == pytest.approx(83.3, rel=TOL)
    assert e['V'] == pytest.approx(100.0, rel=TOL)
    assert e['M'] == pytest.approx(166.7, rel=TOL)


def test_fator_1_dobra_a_rigidez():
    r5 = VA.rigidez_viga(.60, .70, 25., .7, .5, 10., 'biapoiada')
    r1 = VA.rigidez_viga(.60, .70, 25., .7, 1., 10., 'biapoiada')
    assert r1['K'] == pytest.approx(2. * r5['K'], rel=1e-9)


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        VA.rigidez_viga(.60, .70, 25., .7, 0., 10., 'biapoiada')
    with pytest.raises(ValueError):
        VA.rigidez_viga(.60, .70, 25., .7, .5, 10., 'apoiada')
    with pytest.raises(ValueError):
        VA.esforcos_viga(20., 0., 'biapoiada')


def test_dimensionar_lateral_calculo_manual():
    """Conta à mão: b 0,80, h 0,75, c 0,05, Øt 8, cantos Ø16 (2·2,0106 = 4,021 cm²), As,nec = 10 cm².
    Pele ≥ 10 − 4,021 = 5,979 cm²; h > 0,60 → s ≤ 20 cm: z_inf = 0,05 + 0,008 + 0,008 = 0,066, z_sup = 0,684,
    0,618/0,20 = 3,09 → n ≥ 3; entre eixos ≥ 10 cm (mínimo prático) → n ≤ 5. Ø8: 5 = 2,51 e Ø10: 5 = 3,93 não bastam;
    Ø12,5: 5 = 6,136; Ø16: 3 = 6,032; Ø20: 3 = 9,42 → a menor área é 3 Ø16, As da face = 10,053 cm², s = 0,618/4."""
    bar = dict(n=5, diameter=16.)
    r = VA.dimensionar_lateral(.80, .75, .05, 8., bar, bar, 10e-4, 0.)
    assert r['ok'] and r['n'] == 3 and r['diameter'] == 16.
    assert r['As_face'] == pytest.approx(10.053e-4, rel=TOL)
    assert r['s'] == pytest.approx(.618 / 4, rel=TOL)


def test_dimensionar_lateral_sem_pele_quando_cantos_bastam():
    bar = dict(n=4, diameter=16.)
    r = VA.dimensionar_lateral(.80, .60, .05, 8., bar, bar, 3e-4, 0.)
    assert r['ok'] and r['n'] == 0


def test_dimensionar_lateral_espacamento_minimo_pratico():
    """b 0,80, h 0,75, As,nec 11,46 cm² (o do exemplo Murthy com a viga, L 6 m): pele ≥ 11,46 − 4,021 = 7,44 cm²;
    com s ≥ 10 cm, n ≤ 5: Ø12,5 5 = 6,14 não basta; Ø16 4 = 8,04 basta (s = 0,618/5 = 0,1236) → 4 Ø16 (não 15 Ø8)."""
    bar = dict(n=5, diameter=16.)
    r = VA.dimensionar_lateral(.80, .75, .05, 8., bar, bar, 11.46e-4, 0.)
    assert r['ok'] and (r['n'], r['diameter']) == (4, 16.)
    assert r['s'] == pytest.approx(.618 / 5, rel=TOL)
