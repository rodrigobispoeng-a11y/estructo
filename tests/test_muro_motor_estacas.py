# P.6c10 (17/11/2026): vindo do MuroCalc (`tests/test_estacas.py`, commit c4b71cf, inalterado até c02aea7) com o motor das estacas
# e do bloco; só os imports trocados para `estructo.fundacoes.muros.motor` e fora os testes do detalhamento, da memória,
# do quantitativo e do DXF do app (módulos que não vieram). Oráculos intactos.
"""Item 6.1 — modelo do binário de estacas (murocalc/estacas.py).

Modelo (Alonso, U. R., *Dimensionamento de Fundações Profundas*, cap. de blocos/estaqueamentos;
Velloso, D. A. & Lopes, F. R., *Fundações*, vol. 2, cap. "Grupos de estacas" — método do bloco
rígido com estacas só axiais; NBR 6122:2022): bloco rígido, estacas articuladas só com esforço
axial, todas com a mesma rigidez axial. Por metro de muro a linha i tem n_i = 1/s_i estacas/m.
  centroide do estaqueamento: x_c = Σ n_i·x_i / Σ n_i
  momento em torno do centroide: M_c = M_O − N·x_c     (M_O em torno da origem O, x = 0, y = 0)
  esforço por estaca: P_i = N/Σn + M_c·e_i/Σ(n·e²),  e_i = x_i − x_c
  esforço por metro da linha: F_i = n_i·P_i
Com DUAS linhas o problema é isostático por metro (Σ F = N; Σ F·x = M_O), então o oráculo é a
estática pura (independente da fórmula geral):
  F_back = (M_O − N·x_front)/(x_back − x_front);  F_front = N − F_back;  P_i = F_i·s_i.
Compressão positiva, tração negativa. Convenções do CLAUDE.md (x para o aterro, y para cima,
origem na aresta inferior externa da base; momentos estabilizantes positivos).

Todos os números esperados abaixo foram calculados À MÃO (escritos, não chamando o código).

Item 8.34a (D-148): os eixos passaram a ser DERIVADOS — x_front = Ø/2 + 0,10 e x_back = B − (Ø/2 +
0,10). Para manter os oráculos À MÃO intactos (x 0,40/1,60 em B 2,00; x 0,40/1,10 em B 1,50) os
trechos abaixo usam Ø 0,60 (0,30 + 0,10 = 0,40): o Ø não entra nas reações do binário, só nas
regras de geometria (s >= Ø, 3Ø, e >= 2,5·Ø — com Ø 0,60 e e 1,20 a verificação da distância entre
eixos fica Não atende, o que não muda o binário).
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import estacas as EST
from estructo.fundacoes.muros.motor import trecho as P

TOL = 0.02          # tolerância relativa do oráculo (2 %, CLAUDE.md); as contas são exatas


def _aprox(v):
    return pytest.approx(v, rel=1e-6, abs=1e-6)


# ============================================================================ núcleo do binário
def test_binario_simetrico_mesmo_espacamento():
    """Duas linhas simétricas, x_f = 0,5 e x_b = 2,5 m, s = 2,0 m nas duas.
    N = 200 kN/m, M_O = 240 kN·m/m (x_R = 1,20 m).
    Mão: n = 0,5 est./m em cada linha; x_c = 1,50; M_c = 240 − 200·1,5 = −60;
    e = −1,0 / +1,0; Σn·e² = 0,5·1 + 0,5·1 = 1,0.
    P_f = 200/1,0 + (−60)(−1,0)/1,0 = 260 kN; P_b = 200 − 60 = 140 kN.
    Estática: F_b = (240 − 200·0,5)/2,0 = 70 kN/m (P_b = 140); F_f = 130 kN/m (P_f = 260)."""
    r = EST.reacoes_binario(200., 240., 0.5, 2.5, 2.0, 2.0)
    assert r['x_c'] == _aprox(1.5)
    assert r['M_c'] == _aprox(-60.)
    assert r['F_front'] == pytest.approx(130., rel=TOL)
    assert r['F_back'] == pytest.approx(70., rel=TOL)
    assert r['P_front'] == pytest.approx(260., rel=TOL)
    assert r['P_back'] == pytest.approx(140., rel=TOL)
    assert r['n_front'] == _aprox(0.5) and r['n_back'] == _aprox(0.5)


def test_binario_tracao_no_tardoz():
    """Caso típico de divisa (L-EXT): resultante perto da ponta.
    N = 100 kN/m, M_O = 20 kN·m/m (x_R = 0,20 m), x_f = 0,30, x_b = 1,50, s = 1,5 m.
    Mão (momentos em torno da linha da frente): F_b·1,2 = 20 − 100·0,3 = −10 → F_b = −8,3333 kN/m
    → P_b = −8,3333·1,5 = −12,5 kN (TRAÇÃO); F_f = 100 + 8,3333 = 108,3333 kN/m → P_f = 162,5 kN."""
    r = EST.reacoes_binario(100., 20., 0.3, 1.5, 1.5, 1.5)
    assert r['P_back'] == pytest.approx(-12.5, rel=TOL)
    assert r['P_front'] == pytest.approx(162.5, rel=TOL)
    assert r['F_back'] == pytest.approx(-8.33333, rel=TOL)
    assert r['P_back'] < 0 < r['P_front']


def test_binario_espacamentos_diferentes():
    """x_f = 0,40 (s_f = 1,0 m → 1 est./m), x_b = 1,60 (s_b = 2,0 m → 0,5 est./m), N = 150 kN/m.
    x_c = (1·0,4 + 0,5·1,6)/1,5 = 0,80 m.
    (a) M_O = 120 (resultante no centroide): M_c = 0 → todas as estacas com 150/1,5 = 100 kN;
        F_f = 100 kN/m, F_b = 50 kN/m (estática: F_b = (120 − 60)/1,2 = 50 ✓).
    (b) M_O = 90: M_c = 90 − 150·0,8 = −30; e_f = −0,4, e_b = +0,8;
        Σn·e² = 1·0,16 + 0,5·0,64 = 0,48; P_f = 100 + (−30)(−0,4)/0,48 = 125 kN;
        P_b = 100 + (−30)(0,8)/0,48 = 50 kN. Estática: F_b = (90 − 60)/1,2 = 25 kN/m → P_b =
        25·2 = 50 ✓; F_f = 125 kN/m → P_f = 125 ✓.
    H = 30 kN/m repartido igualmente por estaca: 30/1,5 = 20 kN por estaca."""
    a = EST.reacoes_binario(150., 120., 0.4, 1.6, 1.0, 2.0, H=30.)
    assert a['x_c'] == _aprox(0.8)
    assert a['P_front'] == pytest.approx(100., rel=TOL)
    assert a['P_back'] == pytest.approx(100., rel=TOL)
    assert a['F_front'] == pytest.approx(100., rel=TOL)
    assert a['F_back'] == pytest.approx(50., rel=TOL)
    assert a['H_estaca'] == pytest.approx(20., rel=TOL)
    b = EST.reacoes_binario(150., 90., 0.4, 1.6, 1.0, 2.0)
    assert b['M_c'] == _aprox(-30.)
    assert b['soma_ne2'] == _aprox(0.48)
    assert b['P_front'] == pytest.approx(125., rel=TOL)
    assert b['P_back'] == pytest.approx(50., rel=TOL)


def test_binario_espacamento_padrao_igual_nas_duas_linhas():
    """s_back omitido = s_front (um só espaçamento longitudinal, como no modelo do projeto)."""
    r = EST.reacoes_binario(200., 240., 0.5, 2.5, 2.0)
    assert r['P_back'] == pytest.approx(140., rel=TOL)


@pytest.mark.parametrize('kw', [
    dict(x_front=1.0, x_back=1.0),            # linhas coincidentes
    dict(x_front=1.5, x_back=1.0),            # tardoz antes da frente
    dict(s_front=0.),                         # espaçamento nulo
    dict(s_front=-1.),                        # espaçamento negativo
    dict(s_back=0.),
    dict(s_back=-2.),
    dict(N=math.nan),
    dict(M=math.inf),
    dict(H=math.nan),
    dict(s_front=None),
])
def test_binario_validacao(kw):
    args = dict(N=100., M=50., x_front=0.4, x_back=1.6, s_front=2.0, s_back=2.0, H=0.)
    args.update(kw)
    with pytest.raises(ValueError):
        EST.reacoes_binario(args['N'], args['M'], args['x_front'], args['x_back'],
                            args['s_front'], args['s_back'], H=args['H'])


# ============================================================================ trecho do example()
def _t1_estacas(**piles):
    """T1 do example() (L-INT, h_muro 3,0, h 0,30, B 2,0, a 0,30, t 0,20, solo 18/30°, q 10,
    Rankine, sem NA) em estacas: x_f = 0,40, x_b = 1,60, s = 2,0 m (Ø 0,60 → eixos pela folga
    de 0,10 m, D-148, iguais aos do oráculo)."""
    p = P.example()
    s = p['segments'][0]
    pl = P.new_piles()
    pl.update(diameter=0.6)
    pl.update(piles)
    s['foundation'] = dict(type='piles', piles=pl)
    return P.validate(p)['segments'][0]


# Forças do T1 calculadas À MÃO (por metro; momentos em torno de O = (0; 0)):
#   base 2,0·0,30·25 = 15,0 kN em x = 1,00 → 15,0; fuste 0,20·2,70·25 = 13,5 kN em x = 0,40 → 5,4
#   solo sobre o talão 1,50·2,70·18 = 72,9 kN em x = 1,25 → 91,125
#   sobrecarga 10·1,50 = 15,0 kN em x = 1,25 → 18,75
#   Ka = tg²(30°) = 1/3; Eh solo = ½·18·3²/3 = 27,0 kN em y = 1,0 → 27,0;
#   Eh sobrecarga = 10·3/3 = 10,0 kN em y = 1,5 → 15,0; Ev = 0 (Rankine, β = 0)
# Característica (ψ = 1; sobrecarga vertical e o seu empuxo, cada um 0 ou 1 — D-34/D-53):
#   (a) sem q:          N = 101,4; M = 111,525 − 27 = 84,525
#                       F_b = (84,525 − 40,56)/1,2 = 36,6375; F_f = 64,7625
#   (b) só empuxo de q: N = 101,4; M = 69,525; F_b = 24,1375; F_f = 77,2625
#   (c) só q vertical:  N = 116,4; M = 103,275; F_b = 47,2625; F_f = 69,1375
#   (d) q completo:     N = 116,4; M = 88,275; F_b = 34,7625; F_f = 81,6375
#   por estaca (×2,0): P_f máx 163,275 (d), mín 129,525 (a); P_b máx 94,525 (c), mín 48,275 (b)
#   H máx = 37 kN/m → por estaca 37/(0,5 + 0,5) = 37 kN
# ELU (γg 1,0/1,4; γe 1,0/1,4; γq 0/1,4 — NBR 8681; NBR 6118:2026 Tab. 11.1), cada grupo à parte:
#   F_f = [Σγ·V·(x_b − x) + Σγ·Mt]/1,2 com V·(1,6) − Mv: concreto 25,2; solo 25,515; q vert 5,25;
#   Mt: empuxo 27, empuxo de q 15 — todos > 0 → F_f máx = 1,4·97,965/1,2 = 114,2925 → P 228,585;
#   F_f mín = (25,2 + 25,515 + 27)/1,2 = 64,7625 → P 129,525
#   F_b = [Σγ·(Mv − 0,4·V) − Σγ·Mt]/1,2 com Mv − 0,4V: concreto 9,0; solo 61,965; q vert 12,75
#   F_b mín = (9,0 + 61,965 − 1,4·42)/1,2 = 10,1375 → P 20,275;
#   F_b máx = (1,4·83,715 − 27)/1,2 = 75,1675 → P 150,335
#   H máx ELU = 1,4·37 = 51,8 kN/m → 51,8 kN por estaca


@pytest.mark.usefixtures('estacas_antes_872')
def test_t1_caracteristica_envoltoria():
    r = EST.binario_trecho(_t1_estacas())
    c = r['combinacoes']['CARACTERISTICA']
    assert c['frente']['P_max'] == pytest.approx(163.275, rel=TOL)
    assert c['frente']['P_min'] == pytest.approx(129.525, rel=TOL)
    assert c['tardoz']['P_max'] == pytest.approx(94.525, rel=TOL)
    assert c['tardoz']['P_min'] == pytest.approx(48.275, rel=TOL)
    assert c['H_estaca_max'] == pytest.approx(37., rel=TOL)
    # o caso (d) — q completo — está entre os casos com N = 116,4 e M_O = 88,275
    assert any(abs(k['N'] - 116.4) < 1e-6 and abs(k['M_O'] - 88.275) < 1e-6 for k in c['casos'])


@pytest.mark.usefixtures('estacas_antes_872')
def test_t1_elu_envoltoria():
    r = EST.binario_trecho(_t1_estacas())
    c = r['combinacoes']['ELU']
    assert c['frente']['P_max'] == pytest.approx(228.585, rel=TOL)
    assert c['frente']['P_min'] == pytest.approx(129.525, rel=TOL)
    assert c['tardoz']['P_max'] == pytest.approx(150.335, rel=TOL)
    assert c['tardoz']['P_min'] == pytest.approx(20.275, rel=TOL)
    assert c['H_estaca_max'] == pytest.approx(51.8, rel=TOL)
    assert not r['tracao']                      # T1 (L-INT) não traciona nenhuma linha


def test_t1_equilibrio_de_cada_caso():
    """Σ reações = N e Σ reações·x = M_O em TODOS os casos (oráculo: estática do bloco)."""
    s = _t1_estacas()
    r = EST.binario_trecho(s)
    xf, xb = 0.4, 1.6
    for nome in ('CARACTERISTICA', 'ELU'):
        for k in r['combinacoes'][nome]['casos']:
            Ff, Fb = k['P_front'] / 2.0, k['P_back'] / 2.0          # s = 2,0 m
            assert Ff + Fb == pytest.approx(k['N'], abs=1e-9)
            assert Ff * xf + Fb * xb == pytest.approx(k['M_O'], abs=1e-9)


def test_t1_resultantes_por_metro():
    """N, H e M_O do caso característico completo (d), e ponto de referência documentado."""
    r = EST.binario_trecho(_t1_estacas())
    d = [k for k in r['combinacoes']['CARACTERISTICA']['casos']
         if abs(k['N'] - 116.4) < 1e-6 and abs(k['H'] - 37.) < 1e-6]
    assert len(d) == 1
    assert d[0]['M_O'] == pytest.approx(88.275, rel=TOL)
    assert d[0]['x_R'] == pytest.approx(88.275 / 116.4, rel=TOL)
    assert 'x = 0' in r['ponto_referencia'] and 'y = 0' in r['ponto_referencia']


@pytest.mark.usefixtures('estacas_antes_872')
def test_t1_espacamentos_diferentes_por_linha():
    """s_f = 1,0 m e s_b = 2,0 m (campos opcionais spacing_front/spacing_back): por METRO o
    binário de duas linhas é isostático, então F_f e F_b não mudam; P = F·s.
    Caso (d): F_f = 81,6375 → P_f = 81,6375 kN; F_b = 34,7625 → P_b = 69,525 kN.
    Envoltória característica: P_f máx = 81,6375 (d); P_b mín = 2·24,1375 = 48,275 (b)."""
    r = EST.binario_trecho(_t1_estacas(spacing_front=1.0, spacing_back=2.0))
    c = r['combinacoes']['CARACTERISTICA']
    assert r['estacas']['s_front'] == 1.0 and r['estacas']['s_back'] == 2.0
    assert c['frente']['P_max'] == pytest.approx(81.6375, rel=TOL)
    assert c['tardoz']['P_min'] == pytest.approx(48.275, rel=TOL)
    # H por estaca: 37/(1/1,0 + 1/2,0) = 24,6667 kN
    assert c['H_estaca_max'] == pytest.approx(24.6667, rel=TOL)


@pytest.mark.usefixtures('estacas_antes_872')
def test_t1_solo_sobre_a_ponta_so_onde_desfavoravel():
    """h_frente = 0,80 m: solo sobre a ponta 0,30·(0,80 − 0,30)·18 = 2,70 kN/m em x = 0,15
    (D-10: desprezado na fundação direta; aqui 0 ou 1 — D-53).
    Linha da frente, característica (d) + ponta: ΔF_f = 2,7·(1,6 − 0,15)/1,2 = 3,2625 kN/m →
    P_f máx = 163,275 + 2·3,2625 = 169,80 kN.
    Linha do tardoz, (b) + ponta: ΔF_b = 2,7·(0,15 − 0,4)/1,2 = −0,5625 kN/m →
    P_b mín = 48,275 − 1,125 = 47,15 kN."""
    p = P.example()
    s = p['segments'][0]
    s['soil']['h_front'] = 0.8
    pl = P.new_piles()
    pl.update(diameter=0.6)                     # x 0,40/1,60 pela folga de 0,10 m (D-148)
    s['foundation'] = dict(type='piles', piles=pl)
    s = P.validate(p)['segments'][0]
    c = EST.binario_trecho(s)['combinacoes']['CARACTERISTICA']
    assert c['frente']['P_max'] == pytest.approx(169.80, rel=TOL)
    assert c['tardoz']['P_min'] == pytest.approx(47.15, rel=TOL)


def test_l_ext_tracao_no_tardoz_e_aviso():
    """Divisa (L-EXT) sem solo sobre o talão: B = 1,50, a = 1,30, t = 0,20, h = 0,30,
    h_muro 3,0, solo 18/30°, q 10, Rankine. Estacas x_f = 0,40, x_b = 1,10 (s 2,0; Ø 0,60 dá
    esses eixos pela folga de 0,10 m — D-148).
    Mão (plano x = B = 1,50 pela face do aterro — D-28; Ev = 0):
      base 1,5·0,3·25 = 11,25 kN em x = 0,75 → 8,4375; fuste 0,2·2,7·25 = 13,5 em x = 1,40 → 18,9
      N = 24,75; Eh: 27 em y = 1,0 e 10 em y = 1,5 → Mt = 42; M_O = 27,3375 − 42 = −14,6625
      F_b = (−14,6625 − 24,75·0,40)/0,70 = −35,0893 kN/m → P_b = −70,179 kN (TRAÇÃO)
      F_f = 24,75 + 35,0893 = 59,8393 kN/m → P_f = 119,679 kN (caso característico com o
      empuxo da sobrecarga; não há sobrecarga vertical em L-EXT prismático)."""
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'L-EXT'
    s['section'].update(B=1.5, a=1.3)
    pl = P.new_piles()
    pl.update(diameter=0.6)
    s['foundation'] = dict(type='piles', piles=pl)
    s = P.validate(p)['segments'][0]
    r = EST.binario_trecho(s)
    c = r['combinacoes']['CARACTERISTICA']
    assert c['tardoz']['P_min'] == pytest.approx(-70.179, rel=TOL)
    assert c['frente']['P_max'] == pytest.approx(119.679, rel=TOL)
    assert r['tracao']
    assert any('tardoz' in a and 'tração' in a for a in r['avisos'])


@pytest.mark.usefixtures('estacas_antes_872')
def test_equilibrio_com_agua_e_subpressao():
    """Com NA, a subpressão U entra em N e em M_O (tensões totais, D-30). Oráculo: a soma das
    reações por metro tem de ser N = ΣV − γw·U e o momento delas M_O, caso a caso.

    Oráculo à mão do caso característico SEM sobrecarga (T1, NA = 1,5 m da face inferior da
    base, γsat = 20, γw = 10, subpressão linear; Ka = 1/3, plano x = B, H = 3,0):
      σ'h em z = 1,5: 18·1,5/3 = 9,0; em z = 3,0: (27 + 10·1,5)/3 = 14,0 kPa
      Eh = ½·9·1,5 + (9 + 14)/2·1,5 = 6,75 + 17,25 = 24,0 kN/m
      Mt solo = 6,75·2,0 + 13,5·0,75 + 3,75·0,5 = 13,5 + 10,125 + 1,875 = 25,5 kN·m/m
      Uh = ½·10·1,5² = 11,25 kN/m em y = 0,5 → 5,625 kN·m/m
      subpressão linear: u = 0 em x = 0 e 10·1,5 = 15 kPa em x = B = 2,0 → U = ½·15·2 = 15 kN/m
        em x = 4/3 → M_U = 20 kN·m/m
      solo sobre o talão (1,50 de largura): 1,5·1,2·20 + 1,5·1,5·18 = 36 + 40,5 = 76,5 kN/m em
        x = 1,25 → 95,625; concreto 28,5 kN/m → 20,4
      N = 28,5 + 76,5 − 15 = 90,0 kN/m
      M_O = 20,4 + 95,625 − 25,5 − 5,625 − 20 = 64,9 kN·m/m
      F_b = (64,9 − 90·0,4)/1,2 = 28,9/1,2 = 24,0833 kN/m → P_b = 48,167 kN
      F_f = 90 − 24,0833 = 65,9167 kN/m → P_f = 131,833 kN"""
    p = P.example()
    s = p['segments'][0]
    s['soil'].update(water_level=1.5, gamma_sat=20.)
    pl = P.new_piles()
    pl.update(diameter=0.6)                     # x 0,40/1,60 pela folga de 0,10 m (D-148)
    s['foundation'] = dict(type='piles', piles=pl)
    s = P.validate(p)['segments'][0]
    r = EST.binario_trecho(s)
    assert r['U'] == pytest.approx(15., rel=TOL)
    assert r['acoes']['M_U'] == pytest.approx(20., rel=TOL)
    g = r['acoes']['grupos']
    assert g['agua']['H'] == pytest.approx(11.25, rel=TOL)
    assert g['empuxo_solo']['H'] == pytest.approx(24.0, rel=TOL)
    assert g['peso_solo']['V'] == pytest.approx(76.5, rel=TOL)
    sem_q = [k for k in r['combinacoes']['CARACTERISTICA']['casos']
             if k['fatores'].get('sobrecarga_empuxo', 0.) == 0.
             and k['fatores'].get('sobrecarga_vertical', 0.) == 0.]
    assert len(sem_q) == 1
    k = sem_q[0]
    assert k['N'] == pytest.approx(90.0, rel=TOL)
    assert k['M_O'] == pytest.approx(64.9, rel=TOL)
    assert k['F_back'] == pytest.approx(24.0833, rel=TOL)
    assert k['P_back'] == pytest.approx(48.167, rel=TOL)
    assert k['P_front'] == pytest.approx(131.833, rel=TOL)
    for nome in ('CARACTERISTICA', 'ELU'):
        for k in r['combinacoes'][nome]['casos']:
            Ff, Fb = k['F_front'], k['F_back']
            assert Ff + Fb == pytest.approx(k['N'], abs=1e-9)
            assert Ff * 0.4 + Fb * 1.6 == pytest.approx(k['M_O'], abs=1e-9)


def test_trecho_em_fundacao_direta_e_recusado():
    s = P.validate(P.example())['segments'][0]
    with pytest.raises(ValueError):
        EST.binario_trecho(s)


@pytest.mark.parametrize('extra', [
    dict(spacing_front=0.),
    dict(spacing_back=-1.),
    dict(spacing_back=0.2),              # menor que Ø 0,60: estacas sobrepostas
])
def test_trecho_espacamento_por_linha_invalido(extra):
    s = _t1_estacas()
    s['foundation']['piles'].update(extra)
    with pytest.raises(ValueError):
        EST.binario_trecho(s)


def test_trecho_linhas_coincidentes_recusado():
    """Item 8.34a (D-148): as linhas coincidem quando e = B − Ø − 0,20 = 0 (B = 0,80 com Ø 0,60) —
    a base não comporta o binário."""
    s = _t1_estacas()
    s['section'].update(B=0.8)
    with pytest.raises(ValueError, match='não comporta'):
        EST.binario_trecho(s)


def test_trecho_x_gravado_e_ignorado():
    """Item 8.34a (D-148): antes, x_back = 1,9 (estaca fora da base) era recusado; agora os x
    gravados são ignorados e os eixos saem da folga de 0,10 m (0,40/1,60 com Ø 0,60, B 2,0)."""
    s = _t1_estacas()
    s['foundation']['piles'].update(x_back=1.9)
    est = EST.binario_trecho(s)['estacas']
    assert (est['x_front'], est['x_back']) == (_aprox(0.4), _aprox(1.6))


def test_avisos_espacamento_e_borda():
    """Os avisos de prática de 3Ø e de borda (D-53 item 8) saíram: decisão do engenheiro de
    2026-10-28 03:25Z (D-148), "mantenha apenas 2,5Ø". O mesmo caso de antes (s 1,0 com Ø 0,60,
    que avisava por s < 3Ø = 1,80) agora é a REGRA nova: s 1,0 < 2,5·Ø = 1,50 → verificação
    "Estacas — espaçamento ao longo do muro" Não atende; s 2,0 ≥ 1,50 → Atende. O binário (oráculo
    acima) não depende de s por metro e não muda."""
    assert not EST.binario_trecho(_t1_estacas())['avisos_geometria']
    assert not EST.binario_trecho(_t1_estacas(spacing=1.0))['avisos_geometria']
    def ch(s):
        return next(c for c in EST.verificar_estacas(s)['checks']
                    if c['verificacao'] == EST.NOME_ESPACAMENTO_LONGITUDINAL)
    assert ch(_t1_estacas())['estado'] == 'Atende'
    c = ch(_t1_estacas(spacing=1.0))
    assert c['estado'] == 'Não atende' and c['valor'] == 1.0 and c['limite'] == pytest.approx(1.5)


def test_nao_altera_o_trecho_e_traz_hipoteses():
    s = _t1_estacas()
    s0 = copy.deepcopy(s)
    r = EST.binario_trecho(s)
    assert s == s0
    assert r['hipoteses'] and any('D-53' in h for h in r['hipoteses'])
    assert r['capacidades'] == dict(compressao=None, tracao=None)


def test_example_todos_os_trechos_equilibrio():
    """Todos os trechos do example() em estacas (padrões do 8.34a: Ø 0,30, folga de 0,10 m — D-148):
    equilíbrio."""
    p = P.example()
    for s in p['segments']:
        s['foundation'] = dict(type='piles', piles=P.new_piles())
    p = P.validate(p)
    for s in p['segments']:
        r = EST.binario_trecho(s)
        pl = s['foundation']['piles']
        for nome in ('CARACTERISTICA', 'ELU'):
            for k in r['combinacoes'][nome]['casos']:
                Ff, Fb = k['P_front'] / pl['spacing'], k['P_back'] / pl['spacing']
                assert Ff + Fb == pytest.approx(k['N'], abs=1e-9)
                assert Ff * pl['x_front'] + Fb * pl['x_back'] == pytest.approx(k['M_O'], abs=1e-9)
