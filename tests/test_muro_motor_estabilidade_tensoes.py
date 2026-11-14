"""Item 4.4b: tensões na base, base parcialmente comprimida, e/B e σadm (murocalc/estabilidade.py).

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar):

[Das1] Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011), cap. 8,
       Exemplo 8.1 (muro de flexão; forças em test_estabilidade_forcas.py):
       e = B/2 − (ΣMR − ΣMo)/ΣV = 2 − (1128,98 − 379,25)/470,45 = 0,406 m < B/6 = 0,666 m;
       q_toe = ΣV/B·(1 + 6e/B) = 189,2 kN/m²; q_heel = 45,99 kN/m².
       Números conferidos na reprodução do exemplo nas notas de A. A. Basma, *Foundation
       Engineering*, cap. 6, Exemplo 2 (https://pdfcoffee.com/4-t-pdf-free.html).
[Das2] Das, mesma ed., Exemplo 8.2 (muro de gravidade, Coulomb, B = 3,5 m), reproduzido na
       METU CE366 Recitation 5 (2012), problema P2, p. 9 ("Pressure on soil at toe and heel"):
       sem Pp: Mnet = 764,46 − 274,83 = 489,63; x = 489,63/399,75 = 1,22; e = 3,5/2 − 1,22 =
       0,53 m; qmáx = 217,99, qmín = 10,44 kN/m² (calculados com e arredondado = 0,53);
       com Pp: e = 0,20 m; qmáx = 153,37, qmín = 75,05 kN/m².
       https://users.metu.edu.tr/nejan/366/files/Recitation5_RetainingStructures_Part_A_Spring2012-NEW.pdf
[M]    METU CE366, mesma recitação, problema P1 (p. 2–3): ΣV = 655,5; Mr = 1855,75; Mov = 832;
       B = 5 m. O livro não calcula as tensões: cálculo manual [C] com esses números.
[C]    Cálculo manual passo a passo documentado em cada teste.

Fórmulas (Das, cap. 8, "check for bearing capacity failure"; Bowles, *Foundation Analysis and
Design*, 5ª ed., muros de arrimo — pressão no solo sob base rígida excêntrica; Moliterno, *Caderno de Muros de
Arrimo*): |e| <= B/6 → σ = N/B·(1 ± 6e/B); |e| > B/6 → base parcialmente comprimida,
comprimento comprimido 3·(B/2 − |e|), σmáx = 2N/[3·(B/2 − |e|)], σmín = 0.

Convenções: x da ponta (x = 0) para o aterro; momentos em torno da aresta externa inferior da
ponta, estabilizante positivo; e > 0 = resultante deslocada para a ponta.
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import estabilidade as S
from estructo.fundacoes.muros.motor import trecho as P

LIVRO = 0.02
REL = 1e-6


def _trecho(**mods):
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria', 'materials'):
        s[bloco].update(mods.pop(bloco, {}))
    for k, v in mods.pop('drainage', {}).items():
        s['drainage'][k].update(v)
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


# ----------------------------------------------------------------------------- funções básicas
def test_distribuicao_das_8_2_metu_p2():
    """[Das2] e = 0,53 (arredondado no livro): qmáx 217,99, qmín 10,44; e = 0,20: 153,37/75,05."""
    d = S.distribuicao_tensoes(399.75, 3.5, .53)
    assert d['regime'] == 'trapezoidal'
    assert d['sigma_max'] == pytest.approx(217.99, rel=LIVRO)
    assert d['sigma_min'] == pytest.approx(10.44, rel=LIVRO)
    d = S.distribuicao_tensoes(399.75, 3.5, .20)
    assert (d['sigma_max'], d['sigma_min']) == pytest.approx((153.37, 75.05), rel=LIVRO)
    assert d['comprimento'] == pytest.approx(3.5, rel=REL)


def test_distribuicao_das_8_1():
    """[Das1] N = 470,45, B = 4, e = 0,406: q_toe 189,2; q_heel 45,99."""
    d = S.distribuicao_tensoes(470.45, 4., .406)
    assert (d['sigma_max'], d['sigma_min']) == pytest.approx((189.2, 45.99), rel=LIVRO)
    assert d['lado_max'] == 'ponta'


def test_distribuicao_parcial_e_negativa_manual():
    """[C] N = 60, B = 2, e = −0,5 (resultante para o talão, |e| > B/6 = 0,333):
    comprimento comprimido 3·(1 − 0,5) = 1,5 m medido do talão (x de 0,5 a 2,0);
    σmáx = 2·60/(3·0,5) = 80 kPa no talão (x = 2); σ(1,25) = 40; σ(0,5) = σ(0) = 0."""
    d = S.distribuicao_tensoes(60., 2., -.5)
    assert d['regime'] == 'parcial' and d['lado_max'] == 'talao'
    assert d['sigma_max'] == pytest.approx(80., rel=REL) and d['sigma_min'] == 0.
    assert d['comprimento'] == pytest.approx(1.5, rel=REL)
    assert d['fracao_comprimida'] == pytest.approx(.75, rel=REL)
    assert S.tensao_em(d, 2.) == pytest.approx(80., rel=REL)
    assert S.tensao_em(d, 1.25) == pytest.approx(40., rel=REL)
    assert S.tensao_em(d, .5) == pytest.approx(0., abs=1e-9)
    assert S.tensao_em(d, 0.) == 0.


def test_distribuicao_trapezoidal_linear_manual():
    """[C] N = 100, B = 2, e = 0,2: σ(0) = 50·1,6 = 80; σ(2) = 50·0,4 = 20; σ(1) = 50."""
    d = S.distribuicao_tensoes(100., 2., .2)
    assert S.tensao_em(d, 0.) == pytest.approx(80., rel=REL)
    assert S.tensao_em(d, 2.) == pytest.approx(20., rel=REL)
    assert S.tensao_em(d, 1.) == pytest.approx(50., rel=REL)


def test_distribuicao_fora_da_base():
    """[C] |e| >= B/2 ou N <= 0: sem equilíbrio na base (σmáx infinita)."""
    for N, e in ((100., 1.0), (100., -1.2), (-5., 0.)):
        d = S.distribuicao_tensoes(N, 2., e)
        assert d['regime'] == 'fora' and math.isinf(d['sigma_max'])


def test_tensao_total_maxima_manual():
    """[C] σ' uniforme 50 (N = 100, B = 2, e = 0) + subpressão linear 0 (ponta) → 30 (talão):
    total = 50 + 15·x → máximo 80 em x = 2."""
    d = S.distribuicao_tensoes(100., 2., 0.)
    sp = dict(pontos=[(0., 0.), (2., 30.)], U=30., x_ap=4 / 3, u_0=0., u_B=30.)
    v, x = S.tensao_total_maxima(d, sp)
    assert (v, x) == pytest.approx((80., 2.), rel=REL)


# ----------------------------------------------------------------------------- T1 do example()
def test_t1_example_pior_caso_manual():
    """[C] T1: N = 101,4; M_estab = 111,525; M_tomb = 42; sem água.
    Sem sobrecarga: e = 1 − 69,525/101,4 = 0,314349 (< B/6 = 0,3333); σmáx = 50,7·(1 +
    6·0,314349/2) = 98,5125; σmín = 2,8875.
    Com sobrecarga (15 kN/m em x = 1,25, M = 18,75): N = 116,4; e = 1 − 88,275/116,4 = 0,241624;
    σmáx = 58,2·(1 + 0,724871) = 100,3875; σmín = 16,0125.
    Pior e/B: sem sobrecarga (0,157175); pior σmáx: com sobrecarga (100,3875 <= 200: atende);
    e/B 0,157 <= 1/6: atende."""
    seg = P.validate(P.example())['segments'][0]
    r = S.tensoes_base(seg)
    assert set(r['casos']) == {'nenhuma', 'sobrecarga'}
    c0, cq = r['casos']['nenhuma'], r['casos']['sobrecarga']
    assert (c0['e'], c0['sigma_max'], c0['sigma_min']) == pytest.approx(
        (0.314349, 98.5125, 2.8875), rel=REL)
    assert (cq['e'], cq['sigma_max'], cq['sigma_min']) == pytest.approx(
        (0.241624, 100.3875, 16.0125), rel=1e-5)          # e do oráculo com 6 casas
    assert r['caso_e'] == 'nenhuma' and r['caso_sigma'] == 'sobrecarga'
    assert r['e_B'] == pytest.approx(0.157175, rel=1e-5)
    assert r['sigma_max'] == pytest.approx(100.3875, rel=REL)
    assert r['excentricidade']['estado'] == S.ATENDE
    assert r['tensao']['estado'] == S.ATENDE
    assert r['tensao']['limite'] == 200.
    # as mesmas contas do oráculo [C], em frações escritas à mão (antes comparadas com o provisório)
    e0 = 1. - (111.525 - 42.) / 101.4                     # sem sobrecarga
    eq = 1. - (111.525 + 18.75 - 42.) / 116.4             # com sobrecarga
    assert r['e_B'] == pytest.approx(e0 / 2., rel=1e-12)
    assert r['sigma_max'] == pytest.approx(116.4 / 2. * (1. + 6. * eq / 2.), rel=1e-12)
    assert [c['verificacao'] for c in r['checks']] == ['Excentricidade e/B', 'Tensão na base σmáx']
    assert any('com sobrecarga' in m for m in r['tensao']['memoria'])


def test_verificar_trecho_quatro_checks_t1():
    """[C] T1: tombamento 2,655 (atende), deslizamento 0,997 (não atende), e/B e σ atendem →
    pior estado "Não atende"; nomes das quatro verificações de estabilidade (fundação direta,
    modo σadm)."""
    seg = P.validate(P.example())['segments'][0]
    r = S.verificar_trecho(seg)
    assert [c['verificacao'] for c in r['checks']] == ['FS tombamento', 'FS deslizamento',
                                                       'Excentricidade e/B', 'Tensão na base σmáx']
    assert [c['estado'] for c in r['checks']] == [S.ATENDE, S.NAO_ATENDE, S.ATENDE, S.ATENDE]
    assert r['estado'] == S.NAO_ATENDE
    assert r['checks'][0]['valor'] == pytest.approx(2.655357, rel=REL)


# ----------------------------------------------------------------------------- base parcial
def test_base_parcialmente_comprimida_b_1_6():
    """[C] T1 com B = 1,6 (talão 1,1): base 0,3·1,6·25 = 12 em 0,8 (M 9,6); fuste 13,5 em 0,4
    (M 5,4); solo 1,1·2,7·18 = 53,46 em 1,05 (M 56,133) → N = 78,96, M = 71,133; M_tomb = 42.
    Sem q: x_R = 29,133/78,96 = 0,368959; e = 0,431041 > B/6 = 0,26667 → parcial;
    σmáx = 2·78,96/(3·0,368959) = 142,6717; comprimento 1,106877 m (69,2 % de B).
    Com q (11 em 1,05, M 11,55): e = 0,347766; σmáx = 132,6156.
    Pior e e σ: sem sobrecarga. e/B = 0,269401 > 1/6 → Não atende; σ 142,67 <= 200 → atende."""
    r = S.tensoes_base(_trecho(section=dict(B=1.6)))
    c0 = r['casos']['nenhuma']
    assert c0['regime'] == 'parcial'
    assert (c0['e'], c0['sigma_max'], c0['comprimento']) == pytest.approx(
        (0.431041, 142.6717, 1.106877), rel=1e-5)
    assert r['casos']['sobrecarga']['sigma_max'] == pytest.approx(132.6156, rel=1e-5)
    assert r['caso_e'] == 'nenhuma' and r['caso_sigma'] == 'nenhuma'
    assert r['excentricidade']['estado'] == S.NAO_ATENDE
    assert r['tensao']['estado'] == S.ATENDE
    assert any('parcialmente comprimida' in m for m in r['tensao']['memoria'])


def test_resultante_fora_da_base():
    """[C] T1 com B = 1,0: base 7,5 em 0,5 (M 3,75); fuste 13,5 (M 5,4); solo 0,5·2,7·18 = 24,3
    em 0,75 (M 18,225) → N = 45,3, M = 27,375 < M_tomb = 42 → x_R < 0: resultante fora da base
    (instável) → e/B e σmáx "Não atende"."""
    r = S.tensoes_base(_trecho(section=dict(B=1.)))
    assert r['casos']['nenhuma']['regime'] == 'fora'
    assert math.isinf(r['sigma_max'])
    assert r['excentricidade']['estado'] == S.NAO_ATENDE
    assert r['tensao']['estado'] == S.NAO_ATENDE
    assert any('fora da base' in m for m in r['tensao']['memoria'])


# ----------------------------------------------------------------------------- água
def test_na_intermediario_subpressao_efetiva_e_total():
    """[C] T1 com NA = 1,0 m (drenagem eficaz), γsat = 20, γw = 10.
    Solo sobre o talão: 0,7·1,5·20 = 21 + 2,0·1,5·18 = 54 = 75 em x = 1,25 (M 93,75);
    ΣV = 15 + 13,5 + 75 = 103,5; M_estab = 15 + 5,4 + 93,75 = 114,15.
    Empuxo (Ka = 1/3, q = 10): σ'v 10 → 46 (z = 2) → 56 (z = 3): 6,6667 (y 2) + 12 (y 5/3)
    + 15,3333 (y 0,5) + 1,6667 (y 1/3); água ½·10·1² = 5 (y 1/3) → M_tomb = 43,2222.
    Subpressão linear 10 (x = 2) → 0: U = 10 em x = 4/3, M_U = 13,3333.
    Efetiva sem q: N = 93,5; x_R = (114,15 − 43,2222 − 13,3333)/93,5 = 0,615979;
    e = 0,384017 > B/6 → parcial; σ'máx = 187/(3·0,615979) = 101,1932 (ponta, u = 0) —
    total máx = 101,1932 (na ponta; no talão 0 + 10).
    Com q: N = 108,5; e = 0,296365 → trapezoidal: σ'(0) = 54,25·1,889094 = 102,4833;
    σ'(B) = 6,0167; total no talão 16,0167 → total máx 102,4833.
    Pior e/B: sem q (0,192008 > 1/6, não atende); pior σ: com q (102,48 <= 200)."""
    r = S.tensoes_base(_trecho(soil=dict(gamma_sat=20., water_level=1.)))
    assert r['U'] == pytest.approx(10., rel=REL)
    c0, cq = r['casos']['nenhuma'], r['casos']['sobrecarga']
    assert c0['N'] == pytest.approx(93.5, rel=REL)
    assert (c0['e'], c0['sigma_max_efetiva']) == pytest.approx((0.384017, 101.1932), rel=1e-5)
    assert cq['sigma_max_efetiva'] == pytest.approx(102.4833, rel=1e-5)
    assert cq['sigma_max'] == pytest.approx(102.4833, rel=1e-5)
    assert r['caso_e'] == 'nenhuma' and r['caso_sigma'] == 'sobrecarga'
    assert r['e_B'] == pytest.approx(0.192008, rel=1e-5)
    assert r['excentricidade']['estado'] == S.NAO_ATENDE


def test_na_no_topo_tensao_nao_atende():
    """[C] T1 sem dreno (NA = h_solo = 3, D-13), γsat = 20, q = 10 (o empuxo de q entra em
    M_tomb; a força vertical de q é o outro caso): ΣV = 109,5; M_estab = 121,65;
    M_tomb = 75; U = 30 em 4/3 (M_U = 40) — números do teste do 4.4a.
    N = 79,5; x_R = 6,65/79,5 = 0,083648; e = 0,916352 → parcial;
    σ'máx = 159/(3·0,083648) = 633,609 > 200 → Não atende."""
    r = S.tensoes_base(_trecho(soil=dict(gamma_sat=20.),
                               drainage=dict(back_drain=dict(enabled=False))))
    c0 = r['casos']['nenhuma']
    assert c0['N'] == pytest.approx(79.5, rel=REL)
    assert c0['sigma_max'] == pytest.approx(633.609, rel=1e-5)
    assert r['tensao']['estado'] == S.NAO_ATENDE


def test_sigma_comparacao_efetiva_opcional():
    """[C] no trecho do NA intermediário com q, a total máxima coincide com a efetiva
    (máximo na ponta, u = 0); a opção 'efetiva' dá o mesmo número aqui e é aceita."""
    seg = _trecho(soil=dict(gamma_sat=20., water_level=1.))
    r = S.tensoes_base(seg, sigma_comparacao='efetiva')
    assert r['sigma_max'] == pytest.approx(102.4833, rel=1e-5)
    with pytest.raises(ValueError):
        S.tensoes_base(seg, sigma_comparacao='outra')


# ----------------------------------------------------------------------------- L-EXT
def test_l_ext_trapezoidal_cunha_desfavoravel():
    """[C] L-EXT trapezoidal (test_estabilidade_forcas): N_estab = 35,25; M_estab = 50,55;
    Rankine em x = B: E_q = 10 em y 1,5 + E_γ = 27 em y 1,0 → M_tomb = 42.
    Cunha 4,86 em 1,933333 (M 9,396); sobrecarga sobre a cunha 2,0 em 1,9 (M 3,8).
      nenhuma:            N 35,25; x_R = 8,55/35,25 = 0,242553;  e 0,757447; σ = 96,8860
      cunha:              N 40,11; x_R = 17,946/40,11;           e 0,552580; σ = 59,7649
      sobrecarga:         N 37,25; x_R = 12,35/37,25;            e 0,668456; σ = 74,9022
      cunha + sobrecarga: N 42,11; x_R = 21,746/42,11;           e 0,483591; σ = 54,3626
    Pior: nenhuma (e/B 0,378723 > 1/6 → não atende; σ 96,89 <= 200). Base parcialmente
    comprimida com 36 % de B comprimido (< 2/3 B): aviso de NBR 6122 e sugestão de estacas."""
    seg = _trecho(typology='L-EXT', section=dict(t_top=.2, t_base=.4, tapered=True, a=1.6))
    r = S.tensoes_base(seg)
    assert set(r['casos']) == {'nenhuma', 'cunha_divisa', 'sobrecarga',
                               'cunha_divisa+sobrecarga'}
    esperado = dict(nenhuma=(0.757447, 96.8860), cunha_divisa=(0.552580, 59.7649),
                    sobrecarga=(0.668456, 74.9022), **{'cunha_divisa+sobrecarga':
                                                        (0.483591, 54.3626)})
    for k, (e, s) in esperado.items():
        assert (r['casos'][k]['e'], r['casos'][k]['sigma_max']) == pytest.approx((e, s), rel=1e-5)
    assert r['caso_e'] == 'nenhuma' and r['caso_sigma'] == 'nenhuma'
    assert r['e_B'] == pytest.approx(0.378723, rel=1e-5)
    assert r['excentricidade']['estado'] == S.NAO_ATENDE
    assert r['tensao']['estado'] == S.ATENDE
    assert any('estacas' in a for a in r['avisos'])
    assert any('2/3' in a for a in r['avisos'])


def test_area_comprimida_minima_2_3_com_e_max_afrouxado():
    """[C] e_max_ratio = 0,4 (acima de 5/18): a regra da área comprimida >= 2/3·B (NBR 6122 —
    item a confirmar, D-32) passa a governar.
    L-EXT trapezoidal (teste acima): |e|/B = 0,378723 <= 0,4, mas fração comprimida
    = 3·(B/2 − |e|)/B = 0,727660/2 = 0,363830 < 2/3 → Não atende.
    T1 com B = 1,6 (teste da base parcial): |e|/B = 0,431041/1,6 = 0,269401 <= 0,4 e fração
    1,106877/1,6 = 0,691798 >= 2/3 → Atende."""
    seg = _trecho(typology='L-EXT', section=dict(t_top=.2, t_base=.4, tapered=True, a=1.6),
                  criteria=dict(e_max_ratio=.4))
    r = S.tensoes_base(seg)
    assert r['e_B'] == pytest.approx(0.378723, rel=1e-5)
    assert r['casos']['nenhuma']['fracao_comprimida'] == pytest.approx(0.363830, rel=1e-5)
    assert r['excentricidade']['estado'] == S.NAO_ATENDE
    assert any('área comprimida < 2/3·B (NBR 6122 — item a confirmar, D-32)' in m
               for m in r['excentricidade']['memoria'])
    r = S.tensoes_base(_trecho(section=dict(B=1.6), criteria=dict(e_max_ratio=.4)))
    assert r['e_B'] == pytest.approx(0.269401, rel=1e-5)
    assert r['casos']['nenhuma']['fracao_comprimida'] == pytest.approx(0.691798, rel=1e-5)
    assert r['excentricidade']['estado'] == S.ATENDE


# ----------------------------------------------------------------------------- livros (trecho)
def test_das_8_1_trecho_completo():
    """[Das1] trecho com o fuste do livro (como no 4.4a): e = 0,406; q_toe 189,2; q_heel 45,99."""
    seg = _trecho(section=dict(wall_height=6.7, t_top=.7, t_base=.7, tapered=False,
                               base_height=.7, B=4., a=.7),
                  soil=dict(h_soil=6.7, gamma=18., phi=30., c=0., delta=20., beta=10., q=0.,
                            h_front=1.5, sigma_adm=300.),
                  materials=dict(concrete_weight=23.58))
    f = [x for x in S.forcas_verticais(seg) if x['grupo'] != 'concreto_fuste']
    for nome, pts in (('livro 1', [(.9, .7), (1.4, .7), (1.4, 6.7), (.9, 6.7)]),
                      ('livro 2', [(.7, .7), (.9, .7), (.9, 6.7)])):
        p = S.peso_poligono(pts, 23.58)
        f.append(dict(nome=nome, grupo='concreto_fuste', V=p['V'], x=p['x'], y=p['y'],
                      M=p['V'] * p['x'], uso=S.USO_SEMPRE, estabilizante=True, origem='Das 8.1'))
    r = S.tensoes_base(seg, forcas=f)
    c = r['casos']['nenhuma']
    assert c['e'] == pytest.approx(.406, rel=LIVRO)
    assert c['sigma_max'] == pytest.approx(189.2, rel=LIVRO)
    assert c['sigma_min'] == pytest.approx(45.99, rel=LIVRO)
    assert r['tensao']['estado'] == S.ATENDE


def test_das_8_2_momentos_do_livro():
    """[Das2] a partir de ΣV e Mnet do livro (e exato 0,52516; o livro arredonda e = 0,53):
    qmáx 217,99 (diferença 0,4 % pelo arredondamento de e)."""
    c = S.caso_tensoes(399.75, 764.46, 274.83, 3.5)
    assert c['e'] == pytest.approx(.53, rel=LIVRO)
    assert c['sigma_max'] == pytest.approx(217.99, rel=LIVRO)


def test_metu_p1_tensoes():
    """[M]+[C] com os números do livro: e = 2,5 − (1855,75 − 832)/655,5 = 0,938215 > B/6 →
    parcial; σmáx = 2·655,5/(3·1,561785) = 279,808. Com a sobrecarga do app (105 kN/m em
    x = 3,25, M 341,25): N = 760,5; e = 0,705128 < B/6; σmáx = 152,1·1,846154 = 280,80."""
    c = S.caso_tensoes(655.5, 1855.75, 832., 5.)
    assert c['regime'] == 'parcial'
    assert (c['e'], c['sigma_max']) == pytest.approx((0.938215, 279.808), rel=1e-5)
    seg = _trecho(section=dict(wall_height=8., t_top=.5, t_base=1., tapered=True,
                               base_height=1., B=5., a=1.),
                  soil=dict(h_soil=8., gamma=18., phi=30., c=0., delta=20., beta=0., q=30.,
                            h_front=2.),
                  materials=dict(concrete_weight=24.))
    r = S.tensoes_base(seg)
    assert r['casos']['nenhuma']['e'] == pytest.approx(0.938215, rel=LIVRO)
    assert r['casos']['nenhuma']['sigma_max'] == pytest.approx(279.808, rel=LIVRO)
    assert r['casos']['sobrecarga']['sigma_max'] == pytest.approx(280.80, rel=LIVRO)
    assert r['tensao']['estado'] == S.NAO_ATENDE            # σadm padrão 200


# ----------------------------------------------------------------------------- ganchos
def test_sem_sigma_adm_capacidade_por_parametros_nao_verificado():
    """Gancho do 4.4c: sem σadm (capacidade por parâmetros do solo de fundação) a tensão fica
    "Não verificado"; o e/B continua verificado."""
    seg = copy.deepcopy(P.validate(P.example())['segments'][0])
    seg['soil']['sigma_adm'] = None
    r = S.tensoes_base(seg)
    assert r['tensao']['estado'] == S.NAO_VERIFICADO
    assert r['excentricidade']['estado'] == S.ATENDE
    assert r['estado'] == S.NAO_VERIFICADO


def test_nao_altera_o_trecho():
    seg = P.validate(P.example())['segments'][0]
    antes = copy.deepcopy(seg)
    S.verificar_trecho(seg)
    assert seg == antes
