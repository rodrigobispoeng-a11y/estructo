"""Item 4.5: esforços no fuste (prismático e trapezoidal) e na base, ELU e ELS
(murocalc/esforcos.py).

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar):

Não foi possível conferir, numa fonte acessível, um exemplo de LIVRO de muro de flexão com M e V
de projeto do fuste e da base nas hipóteses deste app (procurados: Moliterno, Marchetti, Nilson,
McCormac, MacGregor — sem o texto em mãos; nenhum valor de livro foi inventado). A validação
contra 3 exemplos de livro é o item 4.9. Aqui os oráculos são CÁLCULOS MANUAIS passo a passo,
com as fórmulas da estática de consoles (Beer & Johnston; Das, *Principles of Foundation
Engineering*, 7ª ed., cap. 8; Bowles, *Foundation Analysis and Design*, 5ª ed., cap. 12):
- console com carga linear por trechos: V = ∫p, M = ∫p·braço; para carga linear de σ_a (na
  face) a σ_b (na ponta livre) num comprimento L, M na face = σ_a·L²/2 + (σ_b − σ_a)·L²/3; na
  ponta (face em x = a, bordo livre em x = 0): M = σ_0·a²/2 + (σ_a − σ_0)·a²/6;
- reação da base pela distribuição linear (Das, cap. 8): |e| <= B/6 → σ = N/B·(1 ± 6e/B);
  |e| > B/6 → triângulo de comprimento c = 3·(B/2 − |e|), σmáx = 2N/c (Bowles; Moliterno).
Os números intermediários foram feitos à mão/calculadora (aritmética pura, sem o pacote).

Convenções: x da ponta (0) para o aterro, y para cima, origem na aresta externa inferior da
base. Fuste: M > 0 traciona a face do aterro. Base: M > 0 traciona a face INFERIOR (ponta),
M < 0 a SUPERIOR (talão); V = resultante das cargas do console para cima.

T1 do example(): H = 3, h = 0,30, B = 2, a = 0,30, t = 0,20, h_solo = 3, γ = 18, φ' = 30°
(Ka = 1/3), q = 10, γc = 25, Rankine, sem água. Altura carregada do fuste: 3,0 − 0,3 = 2,70 m.
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import esforcos as E
from estructo.fundacoes.muros.motor import estabilidade as S
from estructo.fundacoes.muros.motor import trecho as P

# item 8.61: os oráculos à mão deste arquivo usam os padrões de trecho anteriores (cobrimento de 50 mm, sem solo à frente)
pytestmark = pytest.mark.usefixtures('padroes_antes_861')


REL = 1e-6
TOL = 0.02          # tolerância dos oráculos manuais arredondados (≤ 2 %)


def _trecho(**mods):
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria', 'materials', 'foundation'):
        s[bloco].update(mods.pop(bloco, {}))
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


def _t1():
    return P.validate(P.example())['segments'][0]


def _caso(res, comb, **fat):
    """Caso da envoltória com os fatores dados (grupos não citados: o que estiver no caso)."""
    for c in res['combinacoes'][comb]['casos']:
        if all(abs(c['fatores'][k] - v) < 1e-12 for k, v in fat.items()):
            return c
    raise AssertionError(f'caso {fat} não encontrado')


# ----------------------------------------------------------------------------- integração
def test_esforcos_diagrama_manual():
    """[C] Uniforme 10 kPa de y = 0 a 2: V(0) = 20, M(0) = 20·1 = 20; V(1) = 10, M(1) = 5.
    Triângulo 0 (y = 3) → 9 (y = 0): V(0) = 13,5, M(0) = 13,5·1 = 13,5; em y = 1, p = 6:
    V = 6·2/2 = 6, M = 6·2/3 = 4."""
    u = [(2., 10.), (0., 10.)]
    assert E.esforcos_diagrama(u, 0.) == pytest.approx((20., 20.), rel=REL)
    assert E.esforcos_diagrama(u, 1.) == pytest.approx((10., 5.), rel=REL)
    t = [(3., 0.), (0., 9.)]
    assert E.esforcos_diagrama(t, 0.) == pytest.approx((13.5, 13.5), rel=REL)
    assert E.esforcos_diagrama(t, 1.) == pytest.approx((6., 4.), rel=REL)
    assert E.esforcos_diagrama(t, 3.) == (0., 0.)
    # ordem dos pontos e pontos duplos (descontinuidade) não mudam o resultado
    d = [(3., 0.), (1.5, 3.), (1.5, 5.), (0., 8.)]
    V, M = E.esforcos_diagrama(d, 0.)
    assert (V, M) == pytest.approx(E.esforcos_diagrama(list(reversed(d)), 0.), rel=REL)
    # [C] 0→3 em [1,5; 3] (F = 2,25, braço 1,5 + 0,5 = 2,0) e 5→8 em [0; 1,5] (F = 9,75,
    # braço 1,5·(8 + 2·5)/(3·13) = 0,692308): V = 12, M = 4,5 + 6,75 = 11,25
    assert (V, M) == pytest.approx((12., 11.25), rel=REL)


# ----------------------------------------------------------------------------- fuste
def test_fuste_t1_rankine_manual():
    """[C] T1, fuste L-INT, Ka = 1/3, γ = 18, q = 10, altura 2,70 m acima do topo da base:
    V_base = Ka·(q·2,7 + γ·2,7²/2) = (27 + 65,61)/3 = 30,870 kN/m
    M_base = Ka·(q·2,7²/2 + γ·2,7³/6) = (36,45 + 59,049)/3 = 31,833 kN·m/m
    ELU (empuxo de terra γe = 1,4 — NBR 6118:2026, Tab. 11.1, decisão do engenheiro em
    2026-10-22, D-34; sobrecarga γq = 1,4): M = 1,4·59,049/3 + 1,4·36,45/3 = 27,5562 + 17,01 =
    44,5662 (= 1,4·31,833); V = 1,4·65,61/3 + 1,4·27/3 = 30,618 + 12,6 = 43,218 (= 1,4·30,870). Frequente (ψ1 = 0,7): M = (0,7·36,45 + 59,049)/3 =
    28,188, V = (0,7·27 + 65,61)/3 = 28,170. Quase permanente (ψ2 = 0,6): M = 26,973,
    V = 27,270. Meia altura (y = 1,65; 1,35 m de solo acima): M = (10·1,35²/2 + 18·1,35³/6)/3
    = 5,4979; V = (13,5 + 16,4025)/3 = 9,9675."""
    r = E.fuste(_t1())
    c = r['combinacoes']
    assert r['cargas']['metodo'] == 'Rankine'
    assert r['cargas']['altura'] == pytest.approx(2.7, rel=REL)
    assert r['y_engaste'] == pytest.approx(0.3)
    assert (c['RARA']['M_base'], c['RARA']['V_base']) == pytest.approx((31.833, 30.870), rel=REL)
    assert (c['ELU']['M_base'], c['ELU']['V_base']) == pytest.approx((44.5662, 43.218), rel=REL)
    assert (c['FREQUENTE']['M_base'], c['FREQUENTE']['V_base']) == pytest.approx(
        (28.188, 28.170), rel=REL)
    assert (c['QUASE_PERMANENTE']['M_base'], c['QUASE_PERMANENTE']['V_base']) == pytest.approx(
        (26.973, 27.270), rel=REL)
    am = c['RARA']['amostras']
    assert len(am) == 21 and am[0]['y'] == pytest.approx(.3) and am[-1]['y'] == pytest.approx(3.)
    assert am[10]['y'] == pytest.approx(1.65)
    assert (am[10]['M'], am[10]['V']) == pytest.approx((5.497875, 9.9675), rel=REL)
    assert (am[-1]['M'], am[-1]['V']) == pytest.approx((0., 0.), abs=1e-12)
    # M e V crescem para baixo: máximo no engaste
    Ms = [p['M'] for p in am]
    assert Ms == sorted(Ms, reverse=True)
    # função contínua em qualquer y
    # [C] meia altura, ELU: M = 1,4·18·1,35³/18 + 1,4·10·1,35²/6 = 3,444525 + 4,2525 = 7,697025;
    #     V = 1,4·18·1,35²/6 + 1,4·10·1,35/3 = 7,6545 + 6,3 = 13,9545
    V, M = E.esforcos_fuste_em(r['cargas'], 1.65, c['ELU']['fatores'])
    assert (M, V) == pytest.approx((7.697025, 13.9545), rel=REL)


def test_fuste_t1_d_prismatico(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[C] d = t − c_solo − Ø_dist − Ø/2 = 0,20 − 0,05 − 0,0063 − 0,005 = 0,1387 m (constante);
    N_base = 25·0,20·2,70 = 13,5 kN/m."""
    r = E.fuste(_t1())
    assert all(g['d'] == pytest.approx(.1387, rel=REL) for g in r['geometria'])
    assert r['d_base'] == pytest.approx(.1387, rel=REL)
    assert r['N_base'] == pytest.approx(13.5, rel=REL)
    # sem barras de distribuição por fora: d = 0,145
    assert E.d_fuste(_t1(), .3, distribuicao_por_fora=False) == pytest.approx(.145, rel=REL)


def test_fuste_trapezoidal_mesmos_esforcos_d_variavel(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[C] T1 trapezoidal (t topo 0,20; t base 0,30): esforços iguais aos do prismático (só
    dependem da carga na face, Rankine vertical — D-34); d(y) = t(y) − 0,0613:
    base 0,2387; meia altura (t = 0,25) 0,1887; topo 0,1387."""
    s = _trecho(section=dict(tapered=True, t_base=.30))
    r = E.fuste(s)
    assert r['combinacoes']['RARA']['M_base'] == pytest.approx(31.833, rel=REL)
    assert r['combinacoes']['ELU']['V_base'] == pytest.approx(43.218, rel=REL)
    g = r['geometria']
    assert (g[0]['d'], g[10]['d'], g[-1]['d']) == pytest.approx((.2387, .1887, .1387), rel=REL)
    assert (g[0]['t'], g[-1]['t']) == pytest.approx((.30, .20), rel=REL)
    assert r['N_base'] == pytest.approx(25 * .25 * 2.7, rel=REL)


def test_fuste_com_na_manual():
    """[C] T1 com NA = 1,50 m (γsat = 20, drenagem eficaz → NA informado). No fuste (pé em
    y = 0,30, topo do solo em y = 3,0): z_w = 1,50; NA a 1,20 m acima do pé.
    Com sobrecarga: σ'v(0) = 10; σ'v(1,5) = 10 + 18·1,5 = 37; σ'v(2,7) = 37 + 10·1,2 = 49;
    σ = Ka·σ'v: 3,3333 → 12,3333 → 16,3333; água 0 → 12 em 1,20 m.
      trecho 1: F = 11,75; centroide a 1,5·(3,333 + 2·12,333)/(3·15,667) = 0,893617 do topo →
               braço 2,7 − 0,893617 = 1,806383 → M = 21,225
      trecho 2: F = (12,333 + 16,333)/2·1,2 = 17,2; centroide a 1,2·45/86 = 0,627907 abaixo
               de z = 1,5 → braço 0,572093 → M = 9,840
      água: F = 7,2; braço 0,4 → M = 2,880
    M_base = 33,945; V_base = 36,15.
    Sem sobrecarga, M do solo = 11,475 + 7,44 = 18,915 (V = 6,75 + 13,2 = 19,95) → parcela da
    sobrecarga M = 12,15 = Ka·q·2,7²/2 (confere), V = 28,95 − 19,95 = 9,0.
    ELU (γe = 1,4 no solo — D-34; γq = 1,4; γágua = 1,4): M = 1,4·18,915 + 1,4·12,15 +
    1,4·2,88 = 26,481 + 17,01 + 4,032 = 47,523; V = 1,4·19,95 + 1,4·9,0 + 1,4·7,2 = 27,93 +
    12,6 + 10,08 = 50,61."""
    s = _trecho(soil=dict(water_level=1.5, gamma_sat=20.))
    r = E.fuste(s)
    c = r['combinacoes']
    assert r['cargas']['nivel_agua'] == pytest.approx(1.2, rel=REL)
    assert (c['RARA']['M_base'], c['RARA']['V_base']) == pytest.approx((33.945, 36.15), rel=REL)
    assert (c['ELU']['M_base'], c['ELU']['V_base']) == pytest.approx((47.523, 50.61), rel=REL)
    g = E.esforcos_fuste_grupos(r['cargas'], .3)
    assert g[E.G_EMPUXO][1] == pytest.approx(18.915, rel=REL)
    assert g[E.G_Q_EMPUXO][1] == pytest.approx(12.15, rel=REL)
    assert g[E.G_AGUA] == pytest.approx((7.2, 2.88), rel=REL)


def test_fuste_na_abaixo_do_topo_da_base_sem_agua():
    """[C] NA = 0,20 m (abaixo do topo da base, 0,30): o fuste não recebe água → igual ao seco."""
    s = _trecho(soil=dict(water_level=.2, gamma_sat=20.))
    r = E.fuste(s)
    assert r['cargas']['nivel_agua'] is None
    assert r['combinacoes']['RARA']['M_base'] == pytest.approx(31.833, rel=REL)


def test_fuste_coulomb_l_int_rankine_governa():
    """[C] Coulomb escolhido, L-INT prismático, δ = 20°: na face vertical Ka_C·cos δ (≈ 0,297·
    0,940 = 0,279) < 1/3 → governa o Rankine (D-34): M = 31,833."""
    s = _trecho(criteria=dict(method='Coulomb'))
    r = E.fuste(s)
    assert r['cargas']['metodo'] == 'Rankine'
    assert set(r['cargas']['candidatos']) == {'Rankine', 'Coulomb'}
    assert r['cargas']['candidatos']['Coulomb'] < r['cargas']['candidatos']['Rankine']
    assert r['combinacoes']['RARA']['M_base'] == pytest.approx(31.833, rel=REL)


def test_fuste_coulomb_l_ext_trapezoidal_governa():
    """[C] L-EXT trapezoidal (t topo 0,20; t base 0,60; a = 1,40; B = 2), Coulomb com δ = 0:
    face do aterro de (2,0; 0,3) a (1,6; 3,0): θ = arctg(0,4/2,7) = 8,4270°.
    Das, cap. 7: Ka = cos²(φ' − θ)/{cos²θ·cos(δ + θ)·[1 + √(sen(δ + φ')·sen(φ' − β)/
    (cos(δ + θ)·cos(θ − β)))]²} = 0,394208; componente horizontal Ka·cos(θ + δ) = 0,389952 >
    1/3 → governa o Coulomb.
    M_base = 0,389952·(36,45 + 59,049) = 37,240; V_base = 0,389952·(27 + 65,61) = 36,113."""
    s = _trecho(typology='L-EXT', section=dict(tapered=True, t_base=.6, a=1.4),
                criteria=dict(method='Coulomb'), soil=dict(delta=0.))
    r = E.fuste(s)
    assert r['cargas']['metodo'] == 'Coulomb'
    assert r['cargas']['theta'] == pytest.approx(8.426969, rel=1e-5)
    c = r['combinacoes']['RARA']
    assert (c['M_base'], c['V_base']) == pytest.approx((37.240, 36.1134), rel=1e-4)


def test_fuste_sem_solo_acima_da_base():
    """[C] h_solo = h: nenhum empuxo no fuste → M = V = 0."""
    s = _trecho(soil=dict(h_soil=.3))
    r = E.fuste(s)
    assert r['cargas']['altura'] == 0.
    assert r['combinacoes']['ELU']['M_base'] == 0. and r['combinacoes']['ELU']['V_base'] == 0.


# ----------------------------------------------------------------------------- base T1
def test_base_t1_caracteristico_com_sobrecarga_manual():
    """[C] T1, todos os fatores 1 (combinação rara, sobrecarga vertical e empuxo dela ligados):
    N = 116,4; M = 88,275 (= 4.4b); e = 0,241624; σ(0) = 100,3875, σ(2) = 16,0125;
    σ(x) = 100,3875 − 42,1875·x.
    PONTA (0 a 0,30, face em 0,30): σ(0,3) = 87,73125; reação F = (100,3875 + 87,73125)/2·0,3
    = 28,21781; M = 100,3875·0,3²/2 + (87,73125 − 100,3875)·0,3²/6 = 4,51744 − 0,18984 =
    4,32759; peso da base 25·0,3·0,3 = 2,25 (braço 0,15 → 0,3375):
    M_ponta = 3,99009 (traciona embaixo); V = 25,96781.
    TALÃO (0,50 a 2,00, face em 0,50): σ(0,5) = 79,29375; F = (79,29375 + 16,0125)/2·1,5 =
    71,47969; M = 79,29375·1,5²/2 + (16,0125 − 79,29375)·1,5²/3 = 89,20547 − 47,46094 =
    41,74453. Cargas: solo 1,5·2,7·18 = 72,9, sobrecarga 15, base 11,25 (todas a 0,75 da face):
    99,15 e 74,3625. M_talão = 41,74453 − 74,3625 = −32,61797 (traciona em cima);
    V = 71,47969 − 99,15 = −27,67031."""
    r = E.esforcos_base(_t1())
    c = _caso(r, 'RARA', peso_concreto=1., peso_solo=1., empuxo_solo=1., sobrecarga_empuxo=1.,
              sobrecarga_vertical=1.)
    assert (c['N'], c['e']) == pytest.approx((116.4, 0.2416237), rel=1e-6)
    assert (c['ponta']['M'], c['ponta']['V']) == pytest.approx((3.990094, 25.967813), rel=1e-6)
    assert (c['talao']['M'], c['talao']['V']) == pytest.approx((-32.617969, -27.670313), rel=1e-6)
    # mesma reação do 4.4b (caso com sobrecarga)
    t = S.tensoes_base(_t1())['casos']['sobrecarga']
    assert c['e'] == pytest.approx(t['e'], rel=1e-12)


def test_base_t1_caracteristico_sem_sobrecarga_vertical_manual():
    """[C] Sem a sobrecarga vertical (empuxo dela ligado — D-17): N = 101,4; e = 0,314349;
    σ(x) = 98,5125 − 47,8125·x. TALÃO: σ(0,5) = 74,60625; F = (74,60625 + 2,8875)/2·1,5 =
    58,12031; M = 74,60625·1,125 + (2,8875 − 74,60625)·0,75 = 83,93203 − 53,78906 = 30,14297;
    cargas 72,9 + 11,25 = 84,15 (braço 0,75 → 63,1125): M = −32,96953; V = −26,02969.
    É o pior M do talão na combinação rara (a sobrecarga sobre o talão ALIVIA o momento)."""
    r = E.esforcos_base(_t1())
    c = _caso(r, 'RARA', sobrecarga_empuxo=1., sobrecarga_vertical=0.)
    assert (c['talao']['M'], c['talao']['V']) == pytest.approx((-32.969531, -26.029688), rel=1e-6)
    env = r['combinacoes']['RARA']['talao']
    assert env['M_min'] == pytest.approx(-32.969531, rel=1e-6)


def test_base_t1_elu_caso_misto_manual():
    """[C] ELU, concreto favorável (1,0), solo 1,4, empuxo do solo γe = 1,4 (D-34, decisão do
    engenheiro em 2026-10-22), sobrecarga (empuxo e vertical) 1,4. Momentos tombadores do T1:
    solo 27, sobrecarga 15 kN·m/m:
    N = 28,5 + 1,4·(72,9 + 15) = 151,56;
    M = 20,4 + 1,4·(91,125 + 18,75) − 1,4·27 − 1,4·15 = 174,225 − 37,8 − 21 = 115,425;
    e = 1 − 115,425/151,56 = 0,238420 (< B/6); σ(0) = 75,78·(1 + 3·0,238420) = 129,9825;
    σ(2) = 75,78·(1 − 3·0,238420) = 21,5775; σ(x) = 129,9825 − 54,2025·x.
    PONTA: σ(0,3) = 113,72175; F = (129,9825 + 113,72175)/2·0,3 = 36,55564;
    M = 129,9825·0,045 + (113,72175 − 129,9825)·0,015 = 5,84921 − 0,24391 = 5,60530;
    peso 2,25·1,0 (0,3375): M = 5,26780; V = 34,30564.
    TALÃO: σ(0,5) = 102,88125; F = (102,88125 + 21,5775)/2·1,5 = 93,34406;
    M = 102,88125·1,125 + (21,5775 − 102,88125)·0,75 = 115,74141 − 60,97781 = 54,76359;
    cargas: solo 1,4·72,9 = 102,06, sobrecarga 21, base 11,25 (braço 0,75): 134,31 e 100,7325;
    M = −45,96891; V = −40,96594 (maior |V| do talão no ELU). Pior que 1,4 × característico
    (M −45,665; V 1,4·(−27,67031) = −38,73844): a envoltória por fator favorável/desfavorável
    é mais conservadora (D-34)."""
    r = E.esforcos_base(_t1())
    c = _caso(r, 'ELU', peso_concreto=1.0, peso_solo=1.4, empuxo_solo=1.4, sobrecarga_empuxo=1.4,
              sobrecarga_vertical=1.4)
    assert c['e'] == pytest.approx(0.2384204, rel=1e-6)
    assert (c['ponta']['M'], c['ponta']['V']) == pytest.approx((5.267801, 34.305638), rel=1e-6)
    assert (c['talao']['M'], c['talao']['V']) == pytest.approx((-45.968906, -40.965938), rel=1e-6)
    assert r['combinacoes']['ELU']['talao']['V'] == pytest.approx(-40.965938, rel=1e-6)


def test_base_t1_elu_parcialmente_comprimida_governa_talao():
    """[C] ELU com concreto e solo FAVORÁVEIS (1,0), empuxo do solo γe = 1,4 (D-34), empuxo
    da sobrecarga e sobrecarga vertical 1,4:
    N = 28,5 + 72,9 + 21 = 122,4; M = 20,4 + 91,125 + 26,25 − 1,4·27 − 1,4·15 = 78,975;
    x_R = 78,975/122,4 = 0,645221; e = 0,354779 > B/6 → base parcialmente comprimida:
    c = 3·(1 − 0,354779) = 1,935662 m; σmáx = 2·122,4/1,935662 = 126,4684 kPa;
    σ(x) = σmáx·(1 − x/c) até x = c, 0 depois. Com L = c − 0,5 = 1,435662:
    TALÃO (0,5 a 2,0): F = σmáx·L²/(2c) = 126,4684·2,061125/3,871324 = 67,33281;
    M = σmáx·L³/(6c) = 126,4684·2,959079/11,613972 = 32,22238; cargas 72,9 + 21 + 11,25 =
    105,15 (braço 0,75 → 78,8625): M = −46,64012; V = −37,81719.
    É o mínimo da envoltória ELU do talão (o PROGRESSO do 4.5 já registrava −46,64 com 1,4)."""
    r = E.esforcos_base(_t1())
    c = _caso(r, 'ELU', peso_concreto=1.0, peso_solo=1.0, empuxo_solo=1.4, sobrecarga_empuxo=1.4,
              sobrecarga_vertical=1.4)
    assert c['regime'] == 'parcial'
    assert c['dist']['comprimento'] == pytest.approx(1.935662, rel=1e-6)
    assert c['dist']['sigma_max'] == pytest.approx(126.468376, rel=1e-6)
    assert (c['talao']['M'], c['talao']['V']) == pytest.approx((-46.640119, -37.817189), rel=1e-6)
    env = r['combinacoes']['ELU']['talao']
    assert env['M_min'] == pytest.approx(-46.640119, rel=1e-6)


def test_base_t1_envoltoria_propriedades():
    """[C] Envoltória = extremos dos casos; 32 casos no ELU (5 grupos × 2 fatores).
    γf único 1,4 × característico (base_caso com todos 1,4): ponta 1,4·3,99009 = 5,58613,
    talão 1,4·(−32,61797) = −45,66516.
    Com γ do empuxo 1,4 (D-34, decisão do engenheiro em 2026-10-22) o caso "todos
    desfavoráveis" (concreto, solo, empuxo do solo, sobrecarga: todos 1,4) É o γf único:
    N = 1,4·116,4 = 162,96; M = 1,4·(20,4 + 91,125 + 18,75) − 1,4·27 − 1,4·15 = 123,585
    (= 1,4·88,275); e = 1 − 123,585/162,96 = 0,241624 (o mesmo do característico) → a reação
    escala por 1,4 e PONTA M = 1,4·3,990094 = 5,586131 (máximo da ponta), V = 1,4·25,967813 =
    36,354938 (maior |V| da ponta). O talão da envoltória (−46,640, caso parcial acima) passa
    o γf único (−45,665)."""
    r = E.esforcos_base(_t1())
    elu = r['combinacoes']['ELU']
    assert len(elu['casos']) == 32
    for nome in ('ponta', 'talao'):
        ms = [c[nome]['M'] for c in elu['casos']]
        assert elu[nome]['M_max'] == max(ms) and elu[nome]['M_min'] == min(ms)
        assert abs(elu[nome]['V']) == max(abs(c[nome]['V']) for c in elu['casos'])
    unico = E.base_caso(r['dados'], {g: 1.4 for g in (E.G_CONCRETO, E.G_SOLO, E.G_EMPUXO,
                                                      E.G_Q_EMPUXO, E.G_Q_VERTICAL)})
    assert unico['ponta']['M'] == pytest.approx(1.4 * 3.990094, rel=1e-6)
    assert unico['talao']['M'] == pytest.approx(1.4 * -32.617969, rel=1e-6)
    assert elu['ponta']['M_max'] >= unico['ponta']['M'] - 1e-9
    assert elu['talao']['M_min'] < unico['talao']['M']
    todos = _caso(r, 'ELU', peso_concreto=1.4, peso_solo=1.4, empuxo_solo=1.4,
                  sobrecarga_empuxo=1.4, sobrecarga_vertical=1.4)
    assert (todos['ponta']['M'], todos['ponta']['V']) == pytest.approx((5.586131, 36.354938),
                                                                       rel=1e-6)
    assert elu['ponta']['M_max'] == pytest.approx(5.586131, rel=1e-6)
    assert elu['ponta']['V'] == pytest.approx(36.354938, rel=1e-6)
    # ELS: frequente e quase permanente entre o sem sobrecarga e a rara
    for nome in ('FREQUENTE', 'QUASE_PERMANENTE'):
        assert len(r['combinacoes'][nome]['casos']) == 4
    assert r['combinacoes']['FREQUENTE']['ponta']['M_max'] < r['combinacoes']['RARA']['ponta']['M_max']
    assert r['avisos'] == []


def test_base_t1_els_frequente_manual():
    """[C] Frequente, sobrecarga com ψ1 = 0,7 (empuxo e vertical): N = 101,4 + 10,5 = 111,9;
    M = 111,525 + 13,125 − 27 − 10,5 = 87,15; e = 1 − 87,15/111,9 = 0,221180;
    σ(0) = 55,95·(1 + 0,66354) = 93,07507; σ(2) = 18,82493. PONTA: σ(0,3) = 81,93754;
    F = 26,25189; M = 93,07507·0,045 + (81,93754 − 93,07507)·0,015 = 4,02133;
    − 0,3375 → 3,68383 (= máximo da ponta na frequente)."""
    r = E.esforcos_base(_t1())
    c = _caso(r, 'FREQUENTE', sobrecarga_empuxo=.7, sobrecarga_vertical=.7)
    assert c['ponta']['M'] == pytest.approx(3.68383, rel=1e-5)
    assert r['combinacoes']['FREQUENTE']['ponta']['M_max'] == pytest.approx(3.68383, rel=1e-5)


def test_base_t1_d(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[C] d da base = h − c_solo − Ø_dist − Ø/2 = 0,30 − 0,05 − 0,0063 − 0,005 = 0,2387."""
    r = E.esforcos_base(_t1())
    assert (r['d_ponta'], r['d_talao']) == pytest.approx((.2387, .2387), rel=REL)


# ----------------------------------------------------------------------------- trapezoidal
def test_base_trapezoidal_cunha_fora_do_talao():
    """[C] T1 trapezoidal (t base 0,30; talão de 0,60 a 2,00, L = 1,40):
    fuste: área 0,675, x̄ = (0,54·0,4 + 0,135·0,53333)/0,675 = 0,426667 → 16,875 kN, M 7,2;
    solo: retângulo 1,4·2,7·18 = 68,04 (x 1,3) + cunha sobre a face 0,135·18 = 2,43
    (x 0,566667) → 70,47, M 89,829; sobrecarga 10·1,5 = 15 (x 1,25); base 15 (x 1).
    N = 117,345; M = 130,779 − 42 = 88,779; e = 0,243436; σ(0) = 101,5215, σ(2) = 15,8235.
    TALÃO: só o retângulo de solo (a cunha está sobre o fuste, não sobre o talão) e a sobrecarga
    sobre o talão 10·1,4 = 14: cargas 68,04 + 14 + 10,5 = 92,54 (braço 0,7 → 64,778);
    reação: σ(0,6) = 75,6126; F = 64,14492; M = 75,6126·0,98 + (15,8235 − 75,6126)·1,96/3 =
    35,10331 → M_talão = −29,67469; V = −28,39508.
    PONTA: F = 28,52825; M = 4,37565 − 0,3375 = 4,03815; V = 26,27825."""
    s = _trecho(section=dict(tapered=True, t_base=.30))
    r = E.esforcos_base(s)
    talao = r['dados']['consoles']['talao']
    solo = sum(k['F'] for k in talao['cargas'] if k['grupo'] == E.G_SOLO)
    assert solo == pytest.approx(68.04, rel=REL)
    c = _caso(r, 'RARA', sobrecarga_empuxo=1., sobrecarga_vertical=1.)
    assert c['e'] == pytest.approx(0.243436, rel=1e-5)
    assert (c['talao']['M'], c['talao']['V']) == pytest.approx((-29.674694, -28.39508), rel=1e-6)
    assert (c['ponta']['M'], c['ponta']['V']) == pytest.approx((4.038147, 26.278245), rel=1e-6)


# ----------------------------------------------------------------------------- água
def test_base_com_na_parcial_manual():
    """[C] T1 com NA = 1,50 (γsat = 20). Forças: concreto 28,5 (M 20,4); solo acima do NA
    1,5·1,5·18 = 40,5 + abaixo 1,5·1,2·20 = 36 → 76,5 (x 1,25; M 95,625); sobrecarga 15
    (M 18,75). Empuxo no plano x = B (H = 3, z_w = 1,5): solo com q: F 11,75 em y = 2,106383
    (24,75) + F 22,25 em y = 0,707865 (15,75); água U = 11,25 em y = 0,5 (5,625) → M_tomb =
    46,125. Subpressão triangular 0 → 15 kPa: U = 15 em x = 4/3 (M_U = 20).
    Caso característico com sobrecarga: N = 120 − 15 = 105; M = 134,775 − 46,125 − 20 = 68,65;
    e = 0,346190 > B/6 → parcial: c = 1,961429; σ'máx = 107,0648.
    TALÃO: σ' + u = 107,0648·(1 − x/c) + 7,5·x (σ' = 0 além de c): F = 72,35323;
    M = 41,05216; cargas 76,5 + 15 + 11,25 = 102,75 (braço 0,75 → 77,0625):
    M = −36,01034; V = −30,39677. PONTA: F = 30,00062; M = 4,60603 − 0,3375 = 4,26853."""
    s = _trecho(soil=dict(water_level=1.5, gamma_sat=20.))
    r = E.esforcos_base(s)
    c = _caso(r, 'RARA', sobrecarga_empuxo=1., sobrecarga_vertical=1., agua=1.)
    assert (c['N'], c['M']) == pytest.approx((105., 68.65), rel=1e-6)
    assert c['regime'] == 'parcial'
    assert (c['talao']['M'], c['talao']['V']) == pytest.approx((-36.010337, -30.39677), rel=1e-6)
    assert (c['ponta']['M'], c['ponta']['V']) == pytest.approx((4.268534, 27.750616), rel=1e-6)
    # mesma resultante do 4.4b
    t = S.tensoes_base(s)['casos']['sobrecarga']
    assert c['e'] == pytest.approx(t['e'], rel=1e-12)
    # ELU: a água tem fatores 1,0 e 1,4 (D-34)
    assert {cc['fatores']['agua'] for cc in r['combinacoes']['ELU']['casos']} == {1.0, 1.4}


# ----------------------------------------------------------------------------- L-EXT
def _lext(**soil):
    so = dict(h_soil=1.5, q=0.)
    so.update(soil)
    return _trecho(typology='L-EXT',
                   section=dict(wall_height=2.0, base_height=.4, B=2.0, t_top=.25, t_base=.25,
                                a=1.75),
                   soil=so)


def test_l_ext_base_comprimida_manual():
    """[C] L-EXT: H = 2, h = 0,40, B = 2, t = 0,25, a = 1,75, h_solo = 1,5, q = 0, Rankine
    (ω = min(β, δ) = 0 → Ev = 0). Eh = 18·1,5²/2/3 = 6,75 em y = 0,5 (M 3,375). Concreto: base
    20 (x 1) + fuste 0,25·1,6·25 = 10 (x 1,875) → 30 e M 38,75.
    Característico: N = 30; e = 1 − 35,375/30 = −0,179167 (resultante para o lado da divisa);
    σ(0) = 15·(1 − 0,5375) = 6,9375; σ(2) = 23,0625; σ(x) = 6,9375 + 8,0625·x.
    PONTA (0 a 1,75, face em 1,75): F = 6,9375·1,75 + 8,0625·1,75²/2 = 24,48633;
    M = 6,9375·1,75²/2 + (8,0625·1,75)·1,75²/6 = 17,82471; peso 10·1,75 = 17,5 (M 15,3125):
    M = 2,51221; V = 6,98633. Sem talão.
    ELU (γ concreto ∈ {1; 1,4}, γ empuxo ∈ {1; 1,4} — D-34), M_r = σ0·a²/2 + (σa − σ0)·a²/6:
      (1; 1,4): N = 30, M = 38,75 − 1,4·3,375 = 34,025, e = 1 − 34,025/30 = −0,134167,
                σ(0) = 15·(1 − 0,4025) = 8,9625, σ(2) = 21,0375, σ(1,75) = 19,52813 →
                F = 8,9625·1,75 + 6,0375·1,75²/2 = 24,92930,
                M_r = 8,9625·1,53125 + 10,56563·0,51042 = 19,11672 → M = 3,80422 (máx.);
      (1,4; 1): N = 42, σ(0) = 7,6875, σ(2) = 34,3125 → M = 2,22510 (mín.);
      (1,4; 1,4): N = 42, M = 54,25 − 4,725 = 49,525, e = −0,179167 (= característico) → tudo
                ×1,4: M = 1,4·2,512207 = 3,51709; V = 1,4·6,986328 = 9,78086 (maior |V|;
                (1,4; 1): F = 33,83789, V = 9,33789; (1; 1,4): V = 7,42930).
    Fuste: altura 1,10: M = 18·1,1³/6/3 = 1,331; V = 18·1,1²/2/3 = 3,63."""
    s = _lext()
    r = E.esforcos_trecho(s)
    b = r['base']
    assert 'talao' not in b['dados']['consoles']
    c = _caso(b, 'RARA', peso_concreto=1., empuxo_solo=1.)
    assert c['e'] == pytest.approx(-0.179167, rel=1e-5)
    assert (c['ponta']['M'], c['ponta']['V']) == pytest.approx((2.512207, 6.986328), rel=1e-6)
    elu = b['combinacoes']['ELU']
    assert len(elu['casos']) == 4 and elu['talao'] is None
    assert elu['ponta']['M_max'] == pytest.approx(3.804219, rel=1e-5)
    assert elu['ponta']['M_min'] == pytest.approx(2.225098, rel=1e-6)
    assert elu['ponta']['V'] == pytest.approx(9.780859, rel=1e-6)
    f = r['fuste']['combinacoes']['RARA']
    assert (f['M_base'], f['V_base']) == pytest.approx((1.331, 3.63), rel=REL)
    assert r['avisos'] == []


def test_l_ext_parcialmente_comprimida_aviso_estacas():
    """[C] L-EXT com H = 3, h_solo = 3 (q = 0): Eh = 18·9/2/3 = 27 em y = 1 (M 27); concreto
    base 20 (x 1) + fuste 0,25·2,6·25 = 16,25 (x 1,875) → N = 36,25; M = 50,46875 − 27 =
    23,46875; x_R = 0,647414; e = 0,352586 > B/6 → parcial: c = 1,942241; σmáx = 37,32801.
    PONTA (0 a 1,75 < c, σ linear): F = 35,89486; M = 39,99151; peso 17,5 (15,3125):
    M = 24,67901; V = 18,39486. Aviso de estacas (resultante fora do núcleo na divisa).
    Fuste (altura 2,6): M = 18·2,6³/6/3 = 17,576; V = 18·2,6²/2/3 = 20,28."""
    s = _trecho(typology='L-EXT', section=dict(wall_height=3.0, base_height=.4, B=2.0, t_top=.25,
                                               t_base=.25, a=1.75), soil=dict(h_soil=3., q=0.))
    r = E.esforcos_trecho(s)
    c = _caso(r['base'], 'RARA', peso_concreto=1., empuxo_solo=1.)
    assert c['regime'] == 'parcial'
    assert c['dist']['sigma_max'] == pytest.approx(37.328007, rel=1e-6)
    assert (c['ponta']['M'], c['ponta']['V']) == pytest.approx((24.679007, 18.394863), rel=1e-6)
    assert any('estacas' in a for a in r['avisos'])
    f = r['fuste']['combinacoes']['RARA']
    assert (f['M_base'], f['V_base']) == pytest.approx((17.576, 20.28), rel=REL)


def test_resultante_fora_da_base_reacao_na_borda():
    """[C] base_caso com concreto 1,0 e empuxo 3,0 no L-EXT de H = 3 (fatores fora das normas,
    só para forçar a resultante fora): N = 36,25; M = 50,46875 − 81 = −30,53 → x_R < 0 →
    resultante fora pelo lado da ponta (e > B/2): reação concentrada N em x = 0 (limite do
    triângulo) → M_ponta = 36,25·1,75 − 15,3125 = 48,125; V = 36,25 − 17,5 = 18,75."""
    s = _trecho(typology='L-EXT', section=dict(wall_height=3.0, base_height=.4, B=2.0, t_top=.25,
                                               t_base=.25, a=1.75), soil=dict(h_soil=3., q=0.))
    d = E.preparar_base(s)
    c = E.base_caso(d, {E.G_CONCRETO: 1., E.G_EMPUXO: 3.})
    assert c['regime'] == 'fora'
    assert (c['ponta']['M'], c['ponta']['V']) == pytest.approx((48.125, 18.75), rel=REL)


# ----------------------------------------------------------------------------- outros
def test_fatores_dos_criterios():
    """[C] Fatores vêm de Critérios: γe = 1,4 (o agrupado da NBR 6118) e γq = 1,5 → ELU do
    fuste do T1 = 1,4·19,683 + 1,5·12,15 = 27,5562 + 18,225 = 45,7812; ψ1 = 0,5 → frequente
    M = (0,5·36,45 + 59,049)/3 = 25,758."""
    s = _trecho(criteria=dict(gamma_g=1.5, gamma_earth=1.4, gamma_q=1.5, psi1=.5, psi2=.3))
    r = E.fuste(s)
    assert r['combinacoes']['ELU']['M_base'] == pytest.approx(45.7812, rel=REL)
    assert r['combinacoes']['FREQUENTE']['M_base'] == pytest.approx(25.758, rel=REL)
    fp = E.fatores_possiveis(s['criteria'], 'ELU')
    assert fp == dict(g=(1.0, 1.5), e=(1.0, 1.4), w=(1.0, 1.4), q=(0.0, 1.5), g0=(0.0, 1.5))
    assert E.fatores_possiveis(P.new_criteria(), 'ELU')['e'] == (1.0, 1.4)   # padrão (D-34)
    assert E.fatores_possiveis(P.new_criteria(), 'RARA')['e'] == (1.0,)
    with pytest.raises(ValueError):
        E.fatores_possiveis(s['criteria'], 'XYZ')


def test_esforcos_nao_altera_trecho():
    s = _t1()
    antes = copy.deepcopy(s)
    E.esforcos_trecho(s)
    assert s == antes


def test_dente_peso_no_console():
    """[C] Dente sob o talão (posição 1,0, largura 0,3, altura 0,3): peso 25·0,3·0,3 = 2,25 kN
    em x = 1,15 entra nas cargas do talão."""
    s = _trecho(section=dict(key=dict(enabled=True, width=.3, height=.3, position=1.0)))
    d = E.preparar_base(s)
    k = [c for c in d['consoles']['talao']['cargas'] if c['nome'] == 'Peso próprio do dente']
    assert len(k) == 1 and (k[0]['F'], k[0]['x']) == pytest.approx((2.25, 1.15), rel=REL)
    assert not any(c['nome'] == 'Peso próprio do dente' for c in d['consoles']['ponta']['cargas'])
    assert math.isfinite(E.esforcos_base(s)['combinacoes']['ELU']['talao']['M_min'])
