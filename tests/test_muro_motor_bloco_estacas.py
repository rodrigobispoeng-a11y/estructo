# P.6c10 (17/11/2026): vindo do MuroCalc (`tests/test_bloco_estacas.py`, commit c4b71cf, inalterado até c02aea7) com o motor das estacas
# e do bloco; só os imports trocados para `estructo.fundacoes.muros.motor` e fora os testes do detalhamento, da memória,
# do quantitativo e do DXF do app (módulos que não vieram). Oráculos intactos.
"""Item 6.2b — base como bloco corrido sobre duas linhas de estacas (murocalc/bloco_estacas.py,
murocalc/esforcos.py, murocalc/dimensionamento.py).

Modelo (docs/DUVIDAS.md D-55):
- classificação: NBR 6118:2026, 22.7.1 — rígido se h ≥ (a − ap)/3; com o fuste excêntrico do muro
  em L, usa-se o maior balanço c_máx: h ≥ 2·c_máx/3 (bloco simétrico equivalente);
- bloco rígido: biela e tirante por metro (Blévot & Frémy, 1967; Montoya, Meseguer & Morán,
  *Hormigón Armado*, encepados rígidos; EHE-08, 58.4.1.2.1.1): nó no centro da metade do fuste
  (x_N = a + t/4), z = 0,85·d, Rst = M_S/z, As = Rst/fyd; σ junto ao fuste = R/((t/2)·sen²θ) ≤
  fcd1 = 0,85·αv2·fcd; σ junto à estaca = P/(A·sen²θ) ≤ fcd3 = 0,72·αv2·fcd (NBR 6118:2026,
  22.3.2), tg θ = z/l;
- bloco flexível: flexão e cortante (19.4.1) nas faces, punção da estaca (19.5);
- longitudinal: viga contínua sobre as estacas da linha, M = q·s²/8, V = 0,625·q·s (dois vãos
  iguais), viga-parede se s/h < 3 (22.4.1) com z = 0,2·(s + 1,5h) (Leonhardt & Mönnig, vol. 2).

Materiais de todos os casos: C30, CA-50, γc 1,4, γs 1,15 →
  fcd = 30/1,4 = 21,4286 MPa; fyd = 500/1,15 = 434,783 MPa; αv2 = 1 − 30/250 = 0,88;
  fcd1 = 0,85·0,88·21,4286 = 16,0286 MPa; fcd3 = 0,72·0,88·21,4286 = 13,5771 MPa;
  σcd = 0,85·fcd = 18,2143 MPa (17.2.2); τRd = 0,25·fctd = 0,25·0,7·0,3·30^(2/3)/1,4 =
  0,362059 MPa (19.4.1); τRd2 = 0,27·0,88·21,4286 = 5,0914 MPa (19.5.3.1).
Todos os números esperados foram calculados À MÃO (fórmulas acima, escritas em cada teste),
sem chamar o código. Tolerância 2 % (CLAUDE.md).
"""
import math

import pytest

from estructo.fundacoes.muros.motor import bloco_estacas as BL
from estructo.fundacoes.muros.motor import dimensionamento as D
from estructo.fundacoes.muros.motor import esforcos as E
from estructo.fundacoes.muros.motor import trecho as P
import muro_motor_geometria_antiga_estacas as GA

# item 8.67: os oráculos deste arquivo são do modelo do bloco anterior (D-55, D-193)
pytestmark = pytest.mark.usefixtures('bloco_antes_867')



@pytest.fixture(autouse=True, scope='module')
def _geometria_antiga_das_estacas():
    """Item 8.34a (D-148): os oráculos deste arquivo usam os eixos INFORMADOS e o Ø 0,40 de antes —
    fixados aqui para o módulo inteiro (tests/geometria_antiga_estacas.py), oráculos intactos."""
    with pytest.MonkeyPatch.context() as mp:
        GA.fixar(mp)
        yield


TOL = 0.02


def ap(v, rel=TOL):
    return pytest.approx(v, rel=rel)


def _check(res, elemento, verificacao):
    return next(c for c in res['checks'] if c['elemento'] == elemento
                and c['verificacao'] == verificacao)


# ============================================================================ caso próprio (núcleo)
# Caso próprio de bloco corrido sobre estacas (tests/caso_bloco_proprio.py): B 1,40, h 0,45,
# estacas Ø0,35 em 0,30 e 1,10 (cotas 30 + 80 + 30; 0,80 m entre as linhas). Carregamento simples
# conhecido: fuste de 30 cm CENTRADO (a = 0,55; xt = 0,85) com Nd = 800 kN/m vertical centrado →
# R = 400 kN/m em cada linha; s = 1,20 m → P = 400·1,20 = 480 kN por estaca. d = 0,39 m
# (h − 0,06, adotado para o oráculo).

def test_bloco_proprio_classificacao_rigido_e_flexivel():
    """22.7.1: (a − ap)/3 = (1,40 − 0,30)/3 = 0,366667 m; com o fuste centrado c_máx = 0,55 e
    2·0,55/3 = 0,366667 (mesmo valor); a equivalente = 2·0,55 + 0,30 = 1,40. h = 0,45 ≥ 0,3667 →
    RÍGIDO; h = 0,35 < 0,3667 → FLEXÍVEL."""
    r = BL.classificar_bloco(0.45, 1.40, 0.55, 0.30)
    assert r['rigido'] and r['h_min'] == ap(0.366667) and r['c_max'] == ap(0.55)
    assert r['a_equivalente'] == ap(1.40)
    assert not BL.classificar_bloco(0.35, 1.40, 0.55, 0.30)['rigido']
    # fuste excêntrico: o maior balanço governa (B 2,0, a 0,30, t 0,20 → c = 1,50 → 1,00 m)
    assert BL.classificar_bloco(0.30, 2.0, 0.30, 0.20)['h_min'] == ap(1.0)


def test_bloco_proprio_biela_tirante_e_As():
    """Lado da ponta: nó em x_N = a + t/4 = 0,55 + 0,075 = 0,625; estaca em 0,30 →
    l = 0,325 m (= e/2 − ap/4 de Blévot, 0,40 − 0,075). M_S = R·l = 400·0,325 = 130 kN·m/m.
    z = 0,85·0,39 = 0,3315 m; Rst = 130/0,3315 = 392,157 kN/m. Conferência com a fórmula de dois
    pilares de Blévot com z = 0,85d (e = 0,80 entre as estacas): Nd·(2e − ap)/(8z) =
    800·(1,60 − 0,30)/(8·0,3315) = 1 040/2,652 = 392,157 ✓ e com a EHE-08: Td = Nd,est·(v +
    0,25a)/(0,85d) = 400·(0,25 + 0,075)/0,3315 = 392,157 ✓ (v = 0,55 − 0,30 = 0,25).
    As = 392,157/434 782,6 = 9,01961e-4 m²/m = 9,0196 cm²/m.
    tg θ = 0,3315/0,325 = 1,02 → θ = 45° + (0,02/2 − 0,02²/4 + 0,02³/12) rad = 45,5673°;
    sen²θ = 1,02²/(1 + 1,02²) = 1,0404/2,0404 = 0,509900;
    Blévot (tg θ = d/l = 0,39/0,325 = 1,2): atan 1,2 = 50,1944°.
    σ fuste = 400/(0,15·0,509900) = 400/0,076485 = 5 229,78 kPa ≤ fcd1 = 16 028,57 kPa;
    σ estaca = 480/(π·0,35²/4·0,509900) = 480/(0,0962113·0,509900) = 480/0,0490581 =
    9 784,3 kPa ≤ fcd3 = 13 577,14 kPa."""
    r = BL.biela_tirante(130., 400., 480., 0.325, 0.39, 0.30, 0.35, 30., 500., 1.4, 1.15)
    assert r['z'] == ap(0.3315)
    assert r['Rst'] == ap(392.157)
    assert r['As'] * 1e4 == ap(9.0196)
    assert r['theta'] == ap(45.5673)
    assert r['theta_blevot'] == ap(50.1944)
    assert r['sen2'] == ap(0.509900)
    assert r['sigma_fuste'] == ap(5229.78)
    assert r['sigma_estaca'] == ap(9784.3)
    assert r['fcd1'] == ap(16028.57) and r['fcd3'] == ap(13577.14)
    assert r['alpha_v2'] == ap(0.88)


def test_bloco_proprio_flexivel_secao_na_face_e_cortante():
    """Mesmo bloco com h = 0,35 (flexível), peso próprio 25·0,35 = 8,75 kN/m² e d = 0,29 m.
    Corpo livre [0; 0,55] (face do fuste): M = 400·(0,55 − 0,30) − 8,75·0,55²/2 = 100 − 1,323438 =
    98,676563 kN·m/m; V = 400 − 8,75·0,55 = 395,1875 kN/m. Talão (simétrico): corpo livre
    [0,85; 1,40], estaca em 1,10: M = 400·0,25 − 8,75·0,55²/2 = 98,676563; V = 395,1875.
    Flexão (17.2.2) com M = 100 (sem o peso): σcd = 0,85·21 428,57 = 18 214,29 kPa;
    y = 0,29 − √(0,29² − 2·100/18 214,29) = 0,29 − √(0,0841 − 0,0109804) = 0,29 − √0,0731196 =
    0,29 − 0,270406 = 0,019594 m; As = 100/(434 782,6·(0,29 − 0,009797)) = 100/121 827,5 =
    8,2083 cm²/m.
    Cortante (19.4.1) com Ø12,5 c/10 = 12,2718 cm²/m: ρ1 = 12,2718e-4/0,29 = 0,0042317; k = 1,6 −
    0,29 = 1,31; τRd = 0,25·1,448234 = 0,362059 MPa; VRd1 = 362,059·1,31·(1,2 + 40·0,0042317)·0,29 =
    474,297·1,369268·0,29 = 188,34 kN/m < 395,19 → o bloco flexível NÃO atende à cortante sem
    estribos (seria preciso aumentar h)."""
    pecas = [dict(tipo='faixa', w=8.75, x0=0., x1=1.40, grupo=E.G_CONCRETO, nome='peso')]
    reac = [(400., 0.30), (400., 1.10)]
    M, V = BL.esforco_secao(pecas, reac, {E.G_CONCRETO: 1.0}, 0.55, 'esq')
    assert M == ap(98.676563) and V == ap(395.1875)
    # lado do talão (simétrico): corpo livre [0,85; 1,40]
    M2, V2 = BL.esforco_secao(pecas, reac, {E.G_CONCRETO: 1.0}, 0.85, 'dir')
    assert M2 == ap(98.676563) and V2 == ap(395.1875)
    fl = D.flexao_simples(100., 1., 0.29, 30., 500., 1.4, 1.15)
    assert fl['As'] * 1e4 == ap(8.2083)
    v = D.vrd1_laje(0.29, 12.271846e-4, 30., 1.4)
    assert v['VRd1'] == ap(188.34) and v['VRd1'] < V


def test_viga_parede_braco_e_armadura():
    """s = 1,5 m, h = 0,6 m: s/h = 2,5 < 3 → viga-parede contínua (22.4.1); z = 0,2·(1,5 + 1,5·0,6)
    = 0,48 m (Leonhardt & Mönnig). q = 91,6384 kN/m: M = 91,6384·1,5²/8 = 25,7733 kN·m;
    V = 0,625·91,6384·1,5 = 85,911 kN; As,vp = 25,7733/(0,48·434 782,6) = 1,23497 cm².
    As,mín = 0,15 %·0,8·0,6 = 7,20 cm² (b = 0,8 m) → As,nec = 7,20 cm².
    s = 2,0, h = 0,30 (s/h = 6,67 ≥ 3): viga comum, sem z de viga-parede."""
    r = BL.viga_longitudinal(91.6384, 1.5, 0.8, 0.6, 0.54685, 30., 500., 1.4, 1.15)
    assert r['viga_parede'] and r['l_h'] == ap(2.5) and r['z_vp'] == ap(0.48)
    assert r['M'] == ap(25.7733) and r['V'] == ap(85.911)
    assert r['As_vp'] * 1e4 == ap(1.23497)
    assert r['As_min'] * 1e4 == ap(7.20) and r['As_nec'] * 1e4 == ap(7.20)
    assert not BL.viga_longitudinal(10., 2.0, 1.0, 0.30, 0.25, 30., 500., 1.4, 1.15)['viga_parede']
    # s/h < 1: z = 0,5·s
    assert BL.viga_longitudinal(10., 0.5, 1.0, 0.60, 0.55, 30., 500., 1.4, 1.15)['z_vp'] == ap(0.25)


def test_comprimento_arco_contorno_c1():
    """Círculo de raio r = 0,6774 entre as faces livres x = −1,6 e x = +0,4 (só a de +0,4 corta):
    u1 = r·(2π − 2·acos(0,4/r)) = 0,6774·(6,28319 − 1,87911) = 2,9834 m. Cortado pelas duas
    (x = −0,6 e +0,4): 0,6774·(6,28319 − 0,96896 − 1,87911) = 2,3299 m. Sem cortes: 2πr = 4,2562."""
    assert BL.comprimento_arco(0.6774, -1.6, 0.4) == ap(2.9834)
    assert BL.comprimento_arco(0.6774, -0.6, 0.4) == ap(2.3299)
    assert BL.comprimento_arco(0.6774, -5., 5.) == ap(2 * math.pi * 0.6774)


def test_puncao_c1_nao_se_aplica_perto_do_fuste_ou_sem_caber():
    """(a) Estaca Ø0,40 com a face a 0,30 m da face do fuste e d = 0,30: 0,30 < 2d = 0,60 → o C'
    não se aplica (carga levada ao fuste por biela direta, como 17.4.1.2.1). (b) faces livres a
    0,20 e 0,30 m da face da estaca, d = 0,30 (2d = 0,60): o contorno corta as duas faces → não
    cabe. (c) d = 0,15 m: k = 1 + √(20/15) = 2,1547 → limitado a 2 (D-55)."""
    a = BL.puncao_estaca(100., 0.40, 0.30, -2.0, 2.0, 0.30, .002, .001, 30., 1.4)
    assert not a['aplica_C1'] and 'face do fuste' in a['motivo_C1'] and a['u1'] is None
    b = BL.puncao_estaca(100., 0.40, 0.30, -0.40, 0.50, 1.50, .002, .001, 30., 1.4)
    assert not b['aplica_C1'] and 'não cabe' in b['motivo_C1']
    c = BL.puncao_estaca(100., 0.40, 0.15, -2.0, 2.0, 1.50, .002, .001, 30., 1.4)
    assert c['aplica_C1'] and c['k_tamanho'] == ap(2.0)


# ============================================================================ T1 do example() em estacas
def _t1(**piles):
    """T1 do example() (L-INT, h_muro 3,0, h 0,30, B 2,0, a 0,30, t 0,20, solo 18/30°, q 10,
    Rankine, sem NA; base Ø10 c/15 nas duas faces, distribuição Ø6,3 c/20; C30, CA-50, c = 5 cm)
    em estacas Ø0,40, s = 2,0 m, linhas em x = 0,40 (SOB o fuste, 0,30–0,50) e 1,60 (talão)."""
    p = P.example()
    s = p['segments'][0]
    pl = P.new_piles()
    pl.update(x_front=0.4, x_back=1.6)
    pl.update(piles)
    s['foundation'] = dict(type='piles', piles=pl)
    return P.validate(p)['segments'][0]


# Oráculo do T1 À MÃO (forças de tests/test_estacas.py; momentos em torno de O):
#   F_b = (M_O − 0,40·N)/1,20 com (Mv − 0,4V) por grupo: concreto 9,0; solo 61,965; q vertical
#   12,75; Mt: empuxo 27; empuxo de q 15 → F_b = [9γc + 61,965γs + 12,75γq − 27γe − 15γqe]/1,2.
#   Talão, corpo livre [x; 2,0] (x ≥ 0,50): base 25·0,3 = 7,5 kN/m², solo 18·2,7 = 48,6 kN/m²,
#   sobrecarga 10 kN/m² de 0,50 a 2,0; F_b em 1,60.
#   Face do fuste (x = 0,50): M = 1,1·F_b − (8,4375γc + 54,675γs + 11,25γq)
#     = −0,1875γc + 2,12625γs + 0,4375γq − 24,75γe − 13,75γqe
#     mínimo (γc 1,4; γs 1,0; γq 0; γe 1,4; γqe 1,4) = −0,2625 + 2,12625 − 34,65 − 19,25
#     = −52,03625 kN·m/m (tração em cima; dM/dx > 0 nesse caso → a face é o mínimo).
#   Tração embaixo no talão: entre a face e a estaca M(x) = F_b·(1,6 − x) − w·(2 − x)²/2, máximo
#     em u = 2 − x = F_b/w: M* = F_b²/(2w) − 0,4·F_b; governa γc = γs = γq = 1,4, γe = 1,0, γqe = 0:
#     F_b = (1,4·83,715 − 27)/1,2 = 75,1675; w = 1,4·66,1 = 92,54 → M* = 0,4612 kN·m/m em x = 1,188.
#   Cortante na face: V = F_b − (11,25γc + 72,9γs + 15γq) = −3,75γc − 21,2625γs − 4,375γq
#     − 22,5γe − 12,5γqe → todos 1,4: V = −90,1425 kN/m.
#   Ponta [0; 0,30] sem estaca (linha da frente sob o fuste): M = −γc·7,5·x²/2 → x = 0,30, γc 1,4:
#     −0,4725 kN·m/m; V = −1,4·7,5·0,30 = −3,15 kN/m.
#   Classificação: c_máx = 1,50 → h_mín = 1,00 m > 0,30 → FLEXÍVEL.

def test_t1_estacas_classificacao_e_esforcos():
    es = E.esforcos_trecho(_t1())
    b = es['base']
    assert b['direta'] is False and b['estacas'] is True and b['rigido'] is False
    assert b['bloco']['classificacao']['h_min'] == ap(1.0)
    assert set(b['combinacoes']) == set(E.COMBINACOES)
    ta = b['combinacoes']['ELU']['talao']
    assert ta['M_min'] == ap(-52.03625) and ta['x_M_min'] == ap(0.50)
    assert ta['M_max'] == ap(0.4612)
    assert ta['x_M_max'] == pytest.approx(1.188, abs=0.01)
    assert ta['V'] == ap(-90.1425) and ta['x_V'] == ap(0.50)
    po = b['combinacoes']['ELU']['ponta']
    assert po['M_min'] == ap(-0.4725)
    assert po['V'] == ap(-3.15)
    assert po['M_max'] == pytest.approx(0., abs=1e-9)        # borda livre: M = 0
    assert b['bloco']['linhas']['frente']['console'] is None   # eixo sob o fuste
    assert b['bloco']['linhas']['tardoz']['console'] == 'talao'


def test_t1_pecas_iguais_as_cargas_do_console_da_base_direta():
    """As cargas do bloco são as dos consoles da base direta (esforcos.preparar_base): no talão
    (corpo livre [0,50; 2,0], fatores 1): base 11,25 + solo 72,9 + sobrecarga 15,0 = 99,15 kN/m,
    todas com o centro em x = 1,25 → M = −99,15·0,75 = −74,3625 kN·m/m (à mão)."""
    s = _t1()
    bl = E.esforcos_trecho(s)['base']['bloco']
    ct = BL.contribuicoes_secao(bl['pecas'], 0.50, 'dir')
    assert sum(m for m, _ in ct.values()) == ap(-74.3625)
    assert sum(v for _, v in ct.values()) == ap(-99.15)
    cons = bl['dados']['consoles']['talao']['cargas']
    assert sum(c['F'] for c in cons) == ap(99.15)


def test_t1_estacas_dimensionamento_flexivel(cortante_eixo_antes_218):     # D-218: oráculo com o cortante no eixo
    """Talão, face superior: Md = 52,03625 (γn = 1, h = 30 cm), d = 0,30 − 0,05 − 0,005 − 0,0063 =
    0,2387 m: y = 0,2387 − √(0,2387² − 2·52,03625/18 214,29) = 0,012285; As = 52,03625/
    (434 782,6·(0,2387 − 0,0061423)) = 5,1464 cm²/m ≤ Ø10 c/15 = 5,236 → Atende.
    Talão, face inferior (M = 0,46) e ponta, face superior (0,47): As,mín = 0,15 %·100·30 = 4,50.
    Cortante do talão: ρ1 = 5,236e-4/0,2387 = 0,0021936; k = 1,3613; VRd1 = 362,059·1,3613·
    (1,2 + 0,087744)·0,2387 = 151,50 kN/m ≥ 90,14 → Atende.
    Punção (só a linha do tardoz: a da frente está sob o fuste): P = 150,335 kN (ELU,
    tests/test_estacas.py); C: τ = 150,335/(π·0,40·0,2387) = 501,18 kPa ≤ 5 091,4; C': face da
    estaca a 1,40 − 0,50 = 0,90 m da face do fuste ≥ 2d = 0,4774 (aplica); r = 0,20 + 2·0,2387 =
    0,6774; faces livres do bloco em x = 0 e 2,0 → relativas −1,60 e +0,40, só a de +0,40 corta
    (contorno parcialmente fora do bloco): u1 = 0,6774·(2π − 2·acos(0,4/0,6774)) = 2,9839 m;
    τ = 150,335/(2,9839·0,2387) = 211,07 kPa; ρ = √(0,0021936·1,5586e-4/0,2387) = 0,0011968;
    k = 1 + √(20/23,87) = 1,9154 (< 2); τRd1 = 0,13·1,9154·(100·0,0011968·30)^(1/3) = 381,28 kPa
    → Atende.
    Longitudinal (item 6.3b, D-57), linha da frente: q = F_f máx ELU = 114,2925 kN/m, s = 2,0,
    b = 1,00 m (0 a 1,00). O d da viga é o da corrida C=COR, que fica por dentro do estribo
    (Ø6,3) e encostada à armadura transversal (Ø10): d = 0,30 − 0,05 − 0,0063 − 0,010 − 0,005 =
    0,2287 m (a versão anterior à 6.3b usava 0,24685, que ignorava o estribo e a transversal).
    M = 114,2925·4/8 = 57,14625 kN·m; flexão (σcd = 18 214,29 kPa): y = 0,2287 − √(0,2287² −
    2·57,14625/18 214,29) = 0,2287 − 0,214543 = 0,014157 m; As = 57,14625/(434 782,6·(0,2287 −
    0,0070784)) = 5,9307 cm² (> As,mín 4,50). A distribuição da base NÃO é detalhada nas faces em
    estacas e não conta. Corridas Ø10 (0,785398 cm²): ⌈5,9307/0,785398⌉ = ⌈7,55⌉ = 8; largura
    útil da faixa 1,00 − 2·0,0613 = 0,8774 m e s_dist = 0,20 → ⌈0,8774/0,20⌉ + 1 = 6; n = 8
    → As,forn = 8·0,785398 = 6,28319 cm² ≥ 5,9307 → Atende. V = 0,625·114,2925·2 = 142,866 kN;
    VRd1: ρ1 = 6,28319e-4/(1,0·0,2287) = 0,0027473; k = 1,6 − 0,2287 = 1,3713; τRd = 0,25·fctd =
    362,059 kPa → VRd1 = 362,059·1,3713·(1,2 + 40·0,0027473)·1,0·0,2287 = 148,735 kN → Atende.
    Linha do tardoz: q = 75,1675; M = 37,58375; As = 3,8574 < As,mín 4,50 → As,nec = 4,50 cm²;
    ⌈4,50/0,785398⌉ = 6 e ⌈0,8774/0,20⌉ + 1 = 6 → 6 barras = 4,71239 cm²; V = 93,959 kN; ρ1 =
    4,71239e-4/0,2287 = 0,0020605 → VRd1 = 362,059·1,3713·1,28242·0,2287 = 145,62 kN →
    Atende."""
    res = D.dimensionar_trecho(_t1())
    sup = _check(res, 'talão', 'Flexão — face superior')
    assert sup['As_nec'] * 1e4 == ap(5.1464) and sup['estado'] == D.ATENDE
    assert _check(res, 'talão', 'Flexão — face inferior')['As_nec'] * 1e4 == ap(4.50)
    assert _check(res, 'ponta', 'Flexão — face superior')['As_nec'] * 1e4 == ap(4.50)
    ct = _check(res, 'talão', 'Cortante sem armadura transversal')
    assert ct['Vd'] == ap(90.1425) and ct['VRd1'] == ap(151.50) and ct['estado'] == D.ATENDE
    c0 = _check(res, 'bloco', 'Punção da estaca — contorno C (bloco flexível)')
    assert c0['valor'] == ap(501.18) and c0['limite'] == ap(5091.43)
    c1 = _check(res, 'bloco', "Punção da estaca — contorno C' (bloco flexível)")
    assert c1['valor'] == ap(211.07) and c1['limite'] == ap(381.28) and c1['estado'] == D.ATENDE
    lf = _check(res, 'bloco', 'Viga longitudinal sobre a linha da frente — flexão')
    assert lf['M'] == ap(57.14625) and lf['As_nec'] * 1e4 == ap(5.9307)
    # item 6.3b: corridas "C=COR" dimensionadas para o As,nec inteiro (a distribuição não conta)
    # — a viga sai de "Não verificado" para "Atende"
    assert lf['As_fornecida'] * 1e4 == ap(6.28319) and lf['estado'] == D.ATENDE
    vf = _check(res, 'bloco', 'Viga longitudinal sobre a linha da frente — cortante')
    assert vf['Vd'] == ap(142.866) and vf['VRd1'] == ap(148.735) and vf['estado'] == D.ATENDE
    lb = _check(res, 'bloco', 'Viga longitudinal sobre a linha do tardoz — flexão')
    assert lb['As_nec'] * 1e4 == ap(4.50)
    assert lb['As_fornecida'] * 1e4 == ap(4.71239) and lb['estado'] == D.ATENDE
    vb = _check(res, 'bloco', 'Viga longitudinal sobre a linha do tardoz — cortante')
    assert vb['Vd'] == ap(93.959) and vb['VRd1'] == ap(145.62) and vb['estado'] == D.ATENDE
    frente_vl = next(v for v in res['elementos']['bloco']['longitudinal'] if v['linha'] == 'frente')
    assert frente_vl['n_barras_corrida'] == 8 and frente_vl['phi_corrida'] == ap(10.0)
    tardoz_vl = next(v for v in res['elementos']['bloco']['longitudinal'] if v['linha'] == 'tardoz')
    assert tardoz_vl['n_barras_corrida'] == 6
    assert not any('armadura longitudinal' in p for p in res['pendencias'])
    # nenhum texto de pendência do plano de trabalho
    assert not any('6.2b' in c['detalhe'] or '6.2b' in c['fonte'] for c in res['checks'])
    assert not any(c['verificacao'] == 'Esforços na base' for c in res['checks'])
    assert res['elementos']['bloco']['classificacao']['rigido'] is False


# ============================================================================ caso rígido (trecho)
def _rigido():
    """T1 modificado: h = 0,60, B = 1,60, a = 0,60 (fuste 0,60–0,80), base Ø12,5 c/12,5 (9,817
    cm²/m) nas duas faces; estacas Ø0,30, s = 1,5 m, x_f = 0,30 (ponta), x_b = 1,30 (talão)."""
    p = P.example()
    s = p['segments'][0]
    s['section'].update(B=1.6, a=0.6, base_height=0.6)
    s['reinforcement'].update(base_top=dict(diameter=12.5, spacing=0.125),
                              base_bottom=dict(diameter=12.5, spacing=0.125))
    pl = P.new_piles()
    pl.update(diameter=0.30, spacing=1.5, x_front=0.3, x_back=1.3)
    s['foundation'] = dict(type='piles', piles=pl)
    return P.validate(p)['segments'][0]


# Oráculo À MÃO do caso rígido (h_muro 3,0; solo 18/30°, q 10, Rankine em x = B, H = 3,0):
#   base 1,6·0,6·25 = 24,0 em 0,80; fuste 0,2·2,4·25 = 12,0 em 0,70; solo 0,8·2,4·18 = 34,56 em
#   1,20; sobrecarga 10·0,8 = 8,0 em 1,20; Eh 27 (y 1,0) e 10 (y 1,5).
#   F_b = M_O − 0,30·N (x_b − x_f = 1,0): (Mv − 0,3V): concreto 12,0 + 4,8 = 16,8; solo 31,104;
#   q 7,2; Mt 27 e 15. F_f = N − F_b: concreto 36 − 16,8 = 19,2; solo 3,456; q 0,8; +27γe +15γqe.
#   Classificação: c_máx = máx(0,60; 0,80) = 0,80 → h_mín = 0,5333 ≤ 0,60 → RÍGIDO.
#   Ponta, nó em x_N = 0,60 + 0,20/4 = 0,65; corpo livre [0; 0,65]: base 25·0,6·0,65 = 9,75 em
#   0,325 (braço 0,325) e F_f em 0,30 (braço 0,35):
#     M_S = 0,35·F_f − 3,16875γc = 3,55125γc + 1,2096γs + 0,28γq + 9,45γe + 5,25γqe
#     máximo (todos 1,4) = 1,4·19,74085 = 27,63719 kN·m/m.
#   d = 0,60 − 0,05 − 0,00625 − 0,0063 = 0,53745; z = 0,85d = 0,456833 m;
#   Rst = 27,63719/0,456833 = 60,4974 kN/m; As = 60,4974/434 782,6 = 1,39144 cm²/m;
#   As,mín = 0,15 %·100·60 = 9,00 → As,nec = 9,00 ≤ 9,817 → Atende.
#   Biela da ponta: R = F_f máx = 1,4·65,456 = 91,6384 kN/m; P = 91,6384·1,5 = 137,458 kN;
#   l = 0,65 − 0,30 = 0,35; tg θ = 0,456833/0,35 = 1,305236 → sen²θ = 0,630128;
#   σ fuste = 91,6384/(0,10·0,630128) = 1 454,28 kPa; σ estaca = 137,458/(0,0706858·0,630128) =
#   3 086,08 kPa.
#   Talão, nó em 0,75, corpo livre [0,75; 1,6]: M_S = 0,55F_b − 5,41875γc − 15,552γs − 3,6γq =
#   3,82125γc + 1,5552γs + 0,36γq − 14,85γe − 8,25γqe → máximo 1,4·5,73645 − 14,85 = −6,81897 < 0:
#   sem tração embaixo → sem tirante; o talão fica à flexão e à cortante (a favor da segurança).
#   Talão na face (x = 0,80): M = 0,5F_b − 4,8γc − 13,824γs − 3,2γq = 3,6γc + 1,728γs + 0,4γq −
#   13,5γe − 7,5γqe → mínimo (1,0; 1,0; 0; 1,4; 1,4) = −24,072 kN·m/m.
#   Ponta na face (x = 0,60): M = 0,3F_f − 2,7γc = 3,06γc + 1,0368γs + 0,24γq + 8,1γe + 4,5γqe →
#   máximo 1,4·16,9368 = 23,7115; mínimo em x = 0,30 (eixo da estaca): −1,4·15·0,3²/2 = −0,945.





# ============================================================================ L-EXT (divisa)
def test_l_ext_estacas_tracao_ponta_com_as_duas_linhas():
    """Divisa (L-EXT) de tests/test_estacas.py: B 1,50, a 1,30, t 0,20, h 0,30; estacas x_f = 0,40 e
    x_b = 1,10 (as duas na ponta), s = 2,0. Combinação rara com o empuxo da sobrecarga: N = 24,75,
    M_O = −14,6625 → F_f = 59,8393, F_b = −35,0893 kN/m (tração no tardoz).
    Face do fuste (x = 1,30), corpo livre [0; 1,30]: M = 0,9·F_f + 0,2·F_b − 7,5·1,3²/2;
    como F_f + F_b = N e 0,4F_f + 1,1F_b = M_O: 0,9F_f + 0,2F_b = 1,3N − M_O = 32,175 + 14,6625 =
    46,8375 → M = 46,8375 − 6,3375 = 40,50 kN·m/m (tração embaixo). Sem o empuxo da sobrecarga:
    M_O = 0,3375 → 32,175 − 0,3375 − 6,3375 = 25,50. Envoltória rara: M_máx = 40,50 em x = 1,30.
    Classificação: c_máx = 1,30 → h_mín = 0,8667 > 0,30 → flexível; viga longitudinal do tardoz
    com q = |F_mín| (tração)."""
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'L-EXT'
    s['section'].update(B=1.5, a=1.3)
    pl = P.new_piles()
    pl.update(x_front=0.4, x_back=1.1, compression=200., tension=50.)
    s['foundation'] = dict(type='piles', piles=pl)
    s = P.validate(p)['segments'][0]
    es = E.esforcos_trecho(s)
    b = es['base']
    assert b['combinacoes']['RARA']['talao'] is None
    po = b['combinacoes']['RARA']['ponta']
    assert po['M_max'] == ap(40.50) and po['x_M_max'] == ap(1.30)
    assert b['bloco']['classificacao']['h_min'] == ap(0.8667)
    assert b['bloco']['linhas']['tardoz']['console'] == 'ponta'
    res = D.dimensionar_trecho(s, es)
    assert res['elementos']['talão'] is None
    lin = b['bloco']['linhas']['tardoz']
    vl = next(v for v in res['elementos']['bloco']['longitudinal'] if v['linha'] == 'tardoz')
    # à mão (ELU): F_b = (M_O − 0,40·N)/0,70 com concreto (Mv − 0,4V) = 27,3375 − 9,9 = 17,4375 e
    # Mt 27 (empuxo) e 15 (empuxo de q): F_b = (17,4375γc − 27γe − 15γqe)/0,7; mínimo (γc 1,0;
    # γe 1,4; γqe 1,4) = (17,4375 − 37,8 − 21)/0,7 = −59,0893 kN/m (tração); máximo (1,4; 1,0; 0)
    # = −3,6964 → a linha do tardoz só traciona e q = |F_mín| = 59,0893 kN/m; M = q·s²/8 =
    # 59,0893·4/8 = 29,5446 kN·m.
    assert lin['F_min'] == ap(-59.0893) and lin['F_max'] == ap(-3.6964)
    assert vl['q'] == ap(59.0893) and vl['M'] == ap(29.5446)


# ============================================================================ integração
def test_fundacao_direta_inalterada():
    """A base direta continua sem o bloco (mesmas chaves de antes)."""
    s = P.validate(P.example())['segments'][0]
    b = E.esforcos_trecho(s)['base']
    assert b['direta'] is True and 'bloco' not in b
    assert D.dimensionar_trecho(s)['elementos']['bloco'] is None






@pytest.mark.usefixtures('estacas_antes_872')
def test_t1_bloco_alto_punção_nao_piora():
    """T1 em estacas com h = 0,90 (h_mín de rigidez 1,00 → ainda flexível): d = 0,90 − 0,05 −
    0,005 − 0,0063 = 0,8387; a face da estaca do tardoz (1,40) fica a 0,90 m da face do fuste
    (0,50) < 2d = 1,6774 → o C' não se aplica e vale a cortante de viga junto à estaca.
    À mão: base 2,0·0,9·25 = 45 em 1,0; fuste 0,2·2,1·25 = 10,5 em 0,40; solo 1,5·2,1·18 = 56,7 em
    1,25; q 15 em 1,25; Eh 27 (y 1,0) e 10 (y 1,5). F_b = (M_O − 0,4N)/1,2 com (Mv − 0,4V):
    concreto 27, solo 48,195, q 12,75. Seção x = 1,40 (corpo livre [1,40; 2,0], com F_b):
    V = F_b − 0,6·(22,5γc + 37,8γs + 10γq) = 9γc + 17,4825γs + 4,625γq − 22,5γe − 12,5γqe;
    mínimo (1,0; 1,0; 0; 1,4; 1,4) = 26,4825 − 49 = −22,5175; máximo 1,4·31,1075 − 22,5 = 21,05;
    na face externa (1,80): |V| = 0,2·1,4·70,3 = 19,68 → VSd = 22,5175 kN/m.
    VRd1: ρ1 = 5,236e-4/0,8387; k = máx(1; 1,6 − 0,8387) = 1,0; VRd1 = 362,059·1,0·(1,2 +
    40·6,243e-4)·0,8387 = 371,97 kN/m → Atende.
    E engrossar não piora: de h = 0,30 a 0,90 nenhuma verificação de punção/cortante junto à
    estaca deixa de atender e nada dá erro (antes, u1 → 0 e τ → ∞)."""
    s = _t1()
    s['section']['base_height'] = 0.9
    res = D.dimensionar_trecho(s)
    assert not any(c['verificacao'].startswith("Punção da estaca — contorno C'")
                   for c in res['checks'])
    v = _check(res, 'bloco', "Cortante junto à estaca (contorno C' não se aplica)")
    assert v['Vd'] == ap(22.5175) and v['VRd1'] == ap(371.97) and v['estado'] == D.ATENDE
    for h in (0.30, 0.50, 0.70, 0.90):
        s = _t1()
        s['section']['base_height'] = h
        res = D.dimensionar_trecho(s)
        for c in res['checks']:
            if c['elemento'] == 'bloco' and ('Punção' in c['verificacao']
                                             or 'junto à estaca' in c['verificacao']):
                assert c['estado'] == D.ATENDE, (h, c['verificacao'], c['detalhe'])
    p = P.example()
    for s in p['segments']:
        pl = P.new_piles()
        pl.update(x_front=0.4, x_back=s['section']['B'] - 0.4)
        s['foundation'] = dict(type='piles', piles=pl)
        s['section']['base_height'] = 0.9
    for s in P.validate(p)['segments']:
        D.dimensionar_trecho(s)


@pytest.mark.usefixtures('estacas_antes_872')
def test_rigido_classificacao_tirante_e_bielas():
    s = _rigido()
    es = E.esforcos_trecho(s)
    b = es['base']
    assert b['rigido'] is True and b['bloco']['classificacao']['h_min'] == ap(0.5333)
    assert b['bloco']['no']['ponta']['x'] == ap(0.65)
    assert b['bloco']['no']['ponta']['M_S'] == ap(27.63719)
    assert b['bloco']['no']['talao']['M_S'] == ap(-6.81897)
    elu = b['combinacoes']['ELU']
    assert elu['ponta']['M_max'] == ap(23.7115) and elu['ponta']['x_M_max'] == ap(0.60)
    assert elu['ponta']['M_min'] == ap(-0.945)
    assert elu['talao']['M_min'] == ap(-24.072) and elu['talao']['x_M_min'] == ap(0.80)
    res = D.dimensionar_trecho(s, es)
    t = _check(res, 'ponta', 'Tirante — face inferior (bloco rígido)')
    assert t['Rst'] == ap(60.4974) and t['As_calc'] * 1e4 == ap(1.39144)
    assert t['As_nec'] * 1e4 == ap(9.00) and t['estado'] == D.ATENDE
    # bloco rígido com tirante na ponta: sem VRd1 na ponta (22.7.2.1); talão sem tirante: VRd1
    assert not any(c['elemento'] == 'ponta' and c['verificacao'].startswith('Cortante')
                   for c in res['checks'])
    assert any(c['elemento'] == 'talão' and c['verificacao'].startswith('Cortante')
               for c in res['checks'])
    assert not any(c['elemento'] == 'talão' and c['verificacao'].startswith('Tirante')
                   for c in res['checks'])
    bf = _check(res, 'bloco', 'Biela junto ao fuste (bloco rígido)')
    assert bf['valor'] == ap(1454.28) and bf['limite'] == ap(16028.57)
    be = _check(res, 'bloco', 'Biela junto à estaca (bloco rígido)')
    assert be['valor'] == ap(3086.08) and be['limite'] == ap(13577.14)
    assert bf['estado'] == be['estado'] == D.ATENDE
    # rígido: sem punção
    assert not any('Punção' in c['verificacao'] for c in res['checks'])
    # longitudinal (viga-parede, s/h = 2,5): q = 91,6384, b = 0,80, As,nec = As,mín = 7,20 cm²
    lf = _check(res, 'bloco', 'Viga longitudinal sobre a linha da frente — flexão')
    assert lf['M'] == ap(25.7733) and lf['As_nec'] * 1e4 == ap(7.20)
    # item 6.3b: a ancoragem do tirante (face interna da estaca, gancho nas duas pontas) é
    # verificada e detalhada pelo detalhamento (feixe em U), não é mais pendência do cálculo
    assert not any('ancorar o tirante' in p for p in res['pendencias'])
    # ELU das estacas iguais às do binário (estacas.binario_trecho) na combinação ELU
    lin = b['bloco']['linhas']
    assert lin['frente']['F_max'] == ap(91.6384) and lin['frente']['P_max'] == ap(137.4576)
    assert lin['tardoz']['F_min'] == ap(-10.896)      # 16,8 + 31,104 − 1,4·42 (tração)
