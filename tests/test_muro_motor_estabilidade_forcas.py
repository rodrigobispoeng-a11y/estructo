"""Item 4.3: forças verticais estabilizantes (murocalc/estabilidade.py, primeira parte).

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar):

[Das] Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011), cap. 8,
      Exemplo 8.1 (muro de flexão com terrapleno inclinado α = 10°): fuste 0,5 m no topo e 0,7 m
      no pé (face LIVRE inclinada), altura do fuste 6 m, base 4,0 × 0,7 m, ponta 0,7 m, talão
      2,6 m, γc = 23,58 kN/m³, γ1 = 18 kN/m³, φ'1 = 30°, H' = 0,7 + 6 + 2,6·tg 10° = 7,158 m,
      Ka = 0,350, Pa = 161,4, Pv = 28,03 kN/m (no fim do talão, braço 4,0 m).
      Tabela de forças (seção: área → peso → braço em relação à ponta → momento):
        1  6 × 0,5          = 3,00  →  70,74 → 1,15 →   81,35
        2  ½ × 0,2 × 6      = 0,60  →  14,15 → 0,83 →   11,79
        3  4 × 0,7          = 2,80  →  66,02 → 2,00 →  132,04
        4  6 × 2,6          = 15,60 → 280,80 → 2,70 →  758,16
        5  ½ × 2,6 × 0,458  = 0,595 →  10,71 → 3,13 →   33,52
        Pv                          →  28,03 → 4,00 →  112,12
        ΣV = 470,45 kN/m; ΣMR = 1128,98 kN·m/m (Mo = 379,25; FS tombamento = 2,98).
      A página do livro não foi consultada: números conferidos na reprodução do exemplo nas notas
      de aula de A. A. Basma, *Foundation Engineering*, cap. 6 "Cantilever Retaining Wall",
      Exemplo 2 (https://pdfcoffee.com/4-t-pdf-free.html), que repete a tabela de Das (lá o peso
      da seção 2 aparece como "15,15" por erro de digitação: 0,6 × 23,58 = 14,15, e a soma
      ΣV = 470,45 só fecha com 14,15).
      Observação: no exemplo a face LIVRE do fuste é a inclinada; no MuroCalc (D-08) a inclinada é
      a do aterro. Por isso o teste de Das monta o trecho com fuste prismático de 0,7 m (o que
      reproduz EXATAMENTE base, solo 4 + 5 e Pv do livro) e confere as peças 1 e 2 do fuste do
      livro com a função de baixo nível `peso_poligono` nos polígonos do livro.

[M]   METU CE366 (Recitation 5, Retaining Structures, 2012), problema P1, p. 1–2 — muro de flexão
      com a face do ATERRO inclinada (mesma hipótese D-08 do app), γc = 24, γ = 18 kN/m³:
        V1 = 0,5·7·24 = 84 → 1,25 → 105;  V2 = 0,5·7·½·24 = 42 → 1,67 → 70;
        V3 = 1·5·24 = 120 → 2,5 → 300;     V4 = 0,5·7·½·18 = 31,5 → 1,83 → 57,75;
        V5 = 3·7·18 = 378 → 3,5 → 1323;    ΣV = 655,5 kN/m; Mr = 1855,75 kN·m/m.
      A sobrecarga q = 30 kPa NÃO entra em ΣV nem em Mr, e o aterro à frente (1 m) também não —
      mesmas hipóteses do app (D-17 resolvida, D-10).
      https://users.metu.edu.tr/nejan/366/files/Recitation5_RetainingStructures_Part_A_Spring2012-NEW.pdf
      (recitação universitária, não livro; já usada no 4.1 para o empuxo do mesmo muro).

[C]   Cálculo manual passo a passo, documentado em cada teste (feito à parte, sem o código).

Convenções (CLAUDE.md): x horizontal para o aterro, y vertical para cima, origem na aresta
inferior da base do lado externo (ponta); M = V·x em torno da origem, estabilizante positivo.
"""
import math

import pytest

from estructo.fundacoes.muros.motor import empuxo as E
from estructo.fundacoes.muros.motor import estabilidade as S
from estructo.fundacoes.muros.motor import trecho as P

# item 8.61: os oráculos à mão deste arquivo usam os padrões de trecho anteriores (cobrimento de 50 mm, sem solo à frente)
pytestmark = pytest.mark.usefixtures('padroes_antes_861')


LIVRO = 0.02          # 2 % (CLAUDE.md)
REL = 1e-9            # cálculos manuais exatos


def _trecho(**mods):
    """Trecho validado: new_segment com alterações em section/soil/criteria/materials/drainage."""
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


def _grupo(forcas, grupo):
    return [f for f in forcas if f['grupo'] == grupo]


def _soma(forcas, chave='V'):
    return sum(f[chave] for f in forcas)


def _um(forcas, grupo):
    fs = _grupo(forcas, grupo)
    assert len(fs) == 1, fs
    return fs[0]


SEM_DRENO = dict(back_drain=dict(enabled=False))


# ----------------------------------------------------------------------------- T1 do example()
def test_t1_example_manual():
    """[C] T1: H = 3, h = 0,30, B = 2,0, a = 0,30, t = 0,20, γc = 25, γ = 18, q = 10, β = 0.
    base   0,30·2,00·25 = 15,0 kN/m, x = 1,00 → M = 15,0
    fuste  0,20·2,70·25 = 13,5 kN/m, x = 0,30 + 0,10 = 0,40 → M = 5,4
    solo   (2,00 − 0,50)·2,70·18 = 72,9 kN/m, x = 0,50 + 1,50/2 = 1,25 → M = 91,125
    sobrecarga 10·1,50 = 15,0 kN/m em x = 1,25 — NÃO estabilizante (D-17 resolvida)
    Ev = 0 (Rankine, β = 0). ΣV estab = 101,4 kN/m (= D-17); ΣM estab = 111,525 kN·m/m."""
    seg = P.validate(P.example())['segments'][0]
    f = S.forcas_verticais(seg)
    base, fuste = _um(f, 'concreto_base'), _um(f, 'concreto_fuste')
    assert (base['V'], base['x'], base['M']) == pytest.approx((15.0, 1.0, 15.0), rel=REL)
    assert (fuste['V'], fuste['x'], fuste['M']) == pytest.approx((13.5, 0.4, 5.4), rel=REL)
    solo = _grupo(f, 'solo_talao')
    assert _soma(solo) == pytest.approx(72.9, rel=REL)
    assert _soma(solo, 'M') == pytest.approx(91.125, rel=REL)
    assert all(s['estabilizante'] and s['uso'] == S.USO_SEMPRE for s in solo)
    q = _um(f, 'sobrecarga_talao')
    assert (q['V'], q['x']) == pytest.approx((15.0, 1.25), rel=REL)
    assert q['estabilizante'] is False and q['uso'] == S.USO_DESFAVORAVEL
    ev = _um(f, 'empuxo_vertical')
    assert ev['V'] == pytest.approx(0., abs=1e-12) and ev['estabilizante'] is True
    r = S.resumo(f)
    assert r['V_estab'] == pytest.approx(101.4, rel=REL)
    assert r['M_estab'] == pytest.approx(111.525, rel=REL)
    assert r['V_desfav'] == pytest.approx(15.0, rel=REL)
    assert r['M_desfav'] == pytest.approx(18.75, rel=REL)
    # as mesmas somas do oráculo [C], escritas à mão (antes comparadas com o módulo provisório)
    assert r['V_estab'] == pytest.approx(15.0 + 13.5 + 72.9, rel=1e-12)
    assert r['M_estab'] == pytest.approx(15.0 + 5.4 + 91.125, rel=1e-12)


def test_momento_e_braco_coerentes_e_citacao():
    for f in S.forcas_verticais(P.validate(P.example())['segments'][2]):
        assert f['M'] == pytest.approx(f['V'] * f['x'], rel=1e-12, abs=1e-12)
        assert f['origem']
        assert f['uso'] in (S.USO_SEMPRE, S.USO_DESFAVORAVEL, S.USO_DESPREZADO)
        assert f['estabilizante'] is (f['uso'] == S.USO_SEMPRE)


# ----------------------------------------------------------------------------- livro: METU P1
def _trecho_metu():
    return _trecho(section=dict(wall_height=8., t_top=.5, t_base=1., tapered=True, base_height=1.,
                                B=5., a=1.),
                   soil=dict(h_soil=8., gamma=18., phi=30., c=0., delta=20., beta=0., q=30.,
                             h_front=2.),
                   materials=dict(concrete_weight=24.))


def test_metu_p1_tabela_de_forcas():
    """[M] ΣV = 655,5; Mr = 1855,75; fuste = V1 + V2; solo = V4 + V5; q e aterro da frente fora."""
    f = S.forcas_verticais(_trecho_metu())
    fuste, base = _um(f, 'concreto_fuste'), _um(f, 'concreto_base')
    assert fuste['V'] == pytest.approx(84 + 42, rel=LIVRO)
    assert fuste['M'] == pytest.approx(105 + 70, rel=LIVRO)
    assert (base['V'], base['M']) == pytest.approx((120., 300.), rel=LIVRO)
    solo = _grupo(f, 'solo_talao')
    assert _soma(solo) == pytest.approx(31.5 + 378, rel=LIVRO)
    assert _soma(solo, 'M') == pytest.approx(57.75 + 1323, rel=LIVRO)
    r = S.resumo(f)
    assert r['V_estab'] == pytest.approx(655.5, rel=LIVRO)
    assert r['M_estab'] == pytest.approx(1855.75, rel=LIVRO)
    # [C] sobrecarga em projeção horizontal sobre o terreno do corpo livre: da face do aterro na
    # cota do terreno (topo do fuste, x = 1 + 0,5 = 1,5) até x = B = 5: 30·3,5 = 105 kN/m em
    # x = 1,5 + 3,5/2 = 3,25 — listada, não estabilizante (o livro não a soma)
    q = _um(f, 'sobrecarga_talao')
    assert (q['V'], q['x']) == pytest.approx((105., 3.25), rel=REL) and not q['estabilizante']
    # aterro à frente (1 m sobre a ponta de 1 m): listado e desprezado (D-10)
    p = _um(f, 'solo_ponta')
    assert p['uso'] == S.USO_DESPREZADO and not p['estabilizante']
    assert (p['V'], p['x']) == pytest.approx((18., 0.5), rel=REL)


# ----------------------------------------------------------------------------- livro: Das 8.1
def test_das_8_1_tabela_de_forcas():
    """[Das] trecho com fuste prismático de 0,7 m (base, solo 4 + 5 e Pv idênticos ao livro);
    fuste do livro (peças 1 e 2, face livre inclinada) por `peso_poligono`."""
    seg = _trecho(section=dict(wall_height=6.7, t_top=.7, t_base=.7, tapered=False,
                               base_height=.7, B=4., a=.7),
                  soil=dict(h_soil=6.7, gamma=18., phi=30., c=0., delta=20., beta=10., q=0.),
                  materials=dict(concrete_weight=23.58))
    f = S.forcas_verticais(seg)
    base = _um(f, 'concreto_base')
    assert (base['V'], base['x'], base['M']) == pytest.approx((66.02, 2.0, 132.04), rel=LIVRO)
    solo = _grupo(f, 'solo_talao')
    assert _soma(solo) == pytest.approx(280.80 + 10.71, rel=LIVRO)
    assert _soma(solo, 'M') == pytest.approx(758.16 + 33.52, rel=LIVRO)
    ev = _um(f, 'empuxo_vertical')
    assert (ev['V'], ev['x'], ev['M']) == pytest.approx((28.03, 4.0, 112.12), rel=LIVRO)
    assert not _grupo(f, 'sobrecarga_talao')                 # q = 0
    # fuste do livro: face livre inclinada de x = 0,7 (pé) a 0,9 (topo); face do aterro em 1,4
    p1 = S.peso_poligono([(.9, .7), (1.4, .7), (1.4, 6.7), (.9, 6.7)], 23.58)
    p2 = S.peso_poligono([(.7, .7), (.9, .7), (.9, 6.7)], 23.58)
    assert (p1['V'], p1['x'], p1['V'] * p1['x']) == pytest.approx((70.74, 1.15, 81.35), rel=LIVRO)
    assert (p2['V'], p2['x'], p2['V'] * p2['x']) == pytest.approx((14.15, .83, 11.79), rel=LIVRO)
    sem_fuste = [x for x in f if x['grupo'] != 'concreto_fuste' and x['estabilizante']]
    V = _soma(sem_fuste) + p1['V'] + p2['V']
    M = _soma(sem_fuste, 'M') + p1['V'] * p1['x'] + p2['V'] * p2['x']
    assert V == pytest.approx(470.45, rel=LIVRO)
    assert M == pytest.approx(1128.98, rel=LIVRO)


def test_peso_poligono_manual():
    """[C] retângulo 2 × 1 com γ = 10: V = 20, centroide (1; 0,5); triângulo (0,0) (3,0) (0,3):
    A = 4,5, centroide (1; 1)."""
    r = S.peso_poligono([(0, 0), (2, 0), (2, 1), (0, 1)], 10.)
    assert (r['area'], r['V'], r['x'], r['y']) == pytest.approx((2., 20., 1., .5), rel=REL)
    t = S.peso_poligono([(0, 0), (3, 0), (0, 3)], 1.)
    assert (t['area'], t['x'], t['y']) == pytest.approx((4.5, 1., 1.), rel=REL)


def test_recortar_faixa_manual():
    """[C] quadrado [0,2]×[0,2] recortado em 0,5 <= y <= 1,5: [0,2]×[0,5;1,5], área 2, ȳ = 1.
    Triângulo (0,0) (2,0) (0,2) recortado em y <= 1: trapézio de área 2 − ½ = 1,5."""
    q = S.recortar_faixa([(0, 0), (2, 0), (2, 2), (0, 2)], .5, 1.5)
    r = S.peso_poligono(q, 1.)
    assert (r['area'], r['x'], r['y']) == pytest.approx((2., 1., 1.), rel=REL)
    t = S.recortar_faixa([(0, 0), (2, 0), (0, 2)], -math.inf, 1.)
    assert S.peso_poligono(t, 1.)['area'] == pytest.approx(1.5, rel=REL)
    assert S.recortar_faixa([(0, 0), (2, 0), (0, 2)], 3., 4.) == []


# ----------------------------------------------------------------------------- L-EXT
def test_l_ext_prismatico_sem_solo_nem_sobrecarga_coulomb_ev():
    """[C] L-EXT, B = 2,0, t = 0,20, a = 1,80, H = 3, h = 0,30; Coulomb na face (θ = 0, δ = 20°):
    base 15,0 em x = 1,0; fuste 13,5 em x = 1,90 (M = 25,65); sem solo nem sobrecarga.
    Ka = cos²30°/{cos 20°·[1 + √(sen 50°·sen 30°/cos 20°)]²} = 0,75/(0,939693·1,638439²)
       = 0,297314;  E = Ka·(½·18·3² + 10·3) = 0,297314·111 = 33,0018 kN/m;
    Ev = E·sen 20° = 11,2873 kN/m no pé da face x = B = 2,0 → M = 22,5746."""
    seg = _trecho(typology='L-EXT', section=dict(a=1.8), criteria=dict(method='Coulomb'))
    f = S.forcas_verticais(seg)
    assert {x['grupo'] for x in f} == {'concreto_base', 'concreto_fuste', 'empuxo_vertical'}
    fuste = _um(f, 'concreto_fuste')
    assert (fuste['V'], fuste['x'], fuste['M']) == pytest.approx((13.5, 1.9, 25.65), rel=REL)
    ev = _um(f, 'empuxo_vertical')
    assert (ev['V'], ev['x'], ev['M']) == pytest.approx((11.2873, 2.0, 22.5746), rel=1e-5)
    r = S.resumo(f)
    assert r['V_estab'] == pytest.approx(15 + 13.5 + 11.2873, rel=1e-5)
    assert r['V_desfav'] == 0.


def test_l_ext_rankine_beta_zero_ev_nulo():
    """[C] Rankine L-EXT: ω = min(β, δ) = 0 → Ev = 0 (D-28)."""
    f = S.forcas_verticais(_trecho(typology='L-EXT', section=dict(a=1.8)))
    assert _um(f, 'empuxo_vertical')['V'] == pytest.approx(0., abs=1e-12)
    assert S.resumo(f)['V_estab'] == pytest.approx(28.5, rel=REL)


def _l_ext_trapezio(metodo):
    return _trecho(typology='L-EXT', criteria=dict(method=metodo),
                   section=dict(t_top=.2, t_base=.4, tapered=True, a=1.6))


def test_l_ext_trapezoidal_rankine_cunha_listada_nao_estabilizante():
    """[C] L-EXT trapezoidal, B = 2,0, a = 1,60, t 0,40 (pé) → 0,20 (topo), Rankine em x = B:
    a cunha de solo entre a face inclinada e x = B está no corpo livre — triângulo (2,0; 0,3),
    (2,0; 3,0), (1,8; 3,0): A = ½·0,2·2,7 = 0,27 m², V = 0,27·18 = 4,86 kN/m em
    x = (2 + 2 + 1,8)/3 = 1,93333. Listada como 'só se desfavorável' (D-08/D-30), não estabiliza.
    Sobrecarga sobre a cunha: 10·0,2 = 2,0 kN/m em x = 1,9, idem.
    Fuste: retângulo 0,2·2,7·25 = 13,5 em 1,70 + triângulo (1,8;0,3) (2,0;0,3) (1,8;3,0)
    0,27·25 = 6,75 em (1,8 + 2,0 + 1,8)/3 = 1,86667 → V = 20,25; M = 22,95 + 12,6 = 35,55."""
    f = S.forcas_verticais(_l_ext_trapezio('Rankine'))
    fuste = _um(f, 'concreto_fuste')
    assert (fuste['V'], fuste['M']) == pytest.approx((20.25, 35.55), rel=REL)
    c = _um(f, 'solo_cunha_divisa')
    assert (c['V'], c['x']) == pytest.approx((4.86, 1.933333333), rel=1e-8)
    assert c['estabilizante'] is False and c['uso'] == S.USO_DESFAVORAVEL
    q = _um(f, 'sobrecarga_cunha_divisa')
    assert (q['V'], q['x']) == pytest.approx((2.0, 1.9), rel=REL) and not q['estabilizante']
    assert not _grupo(f, 'solo_talao') and not _grupo(f, 'sobrecarga_talao')
    r = S.resumo(f)
    assert r['V_estab'] == pytest.approx(15 + 20.25, rel=REL)        # Ev = 0 (β = 0)
    assert r['V_desfav'] == pytest.approx(4.86 + 2.0, rel=REL)


def test_l_ext_trapezoidal_coulomb_sem_cunha():
    """[C] Coulomb L-EXT: o plano é a reta do pé (B, 0) ao ponto da face em h_solo; entre essa reta
    e a face real só há CONCRETO (já contado no fuste/base) — não existe cunha de solo no corpo
    livre (D-30). Ev do 4.1 no ponto de aplicação do plano."""
    seg = _l_ext_trapezio('Coulomb')
    f = S.forcas_verticais(seg)
    assert not _grupo(f, 'solo_cunha_divisa') and not _grupo(f, 'sobrecarga_cunha_divisa')
    emp = E.empuxo_trecho(seg)
    ev = _um(f, 'empuxo_vertical')
    assert (ev['V'], ev['x'], ev['y']) == pytest.approx((emp['Ev'], emp['x_ap'],
                                                         emp['y_ap_secao']), rel=REL)
    assert ev['V'] > 0


# ----------------------------------------------------------------------------- L-INT trapezoidal
def test_l_int_trapezoidal_com_cunha_sobre_a_face():
    """[C] L-INT, B = 2,0, a = 0,30, t 0,40 (pé) → 0,20 (topo), H = 3, h = 0,30:
    fuste = retângulo 0,2·2,7·25 = 13,5 em 0,40 + triângulo (0,5;0,3) (0,7;0,3) (0,5;3,0)
    0,27·25 = 6,75 em 0,56667 → V = 20,25, M = 5,4 + 3,825 = 9,225;
    solo = retângulo (2,0 − 0,7)·2,7·18 = 63,18 em 1,35 (M = 85,293) + cunha sobre a face
    (0,7;0,3) (0,7;3,0) (0,5;3,0) 0,27·18 = 4,86 em 0,63333 (M = 3,078) → V = 68,04, M = 88,371.
    Sobrecarga 10·(2,0 − 0,5) = 15 em 1,25 (largura na cota do terreno, face em 0,50)."""
    seg = _trecho(section=dict(t_top=.2, t_base=.4, tapered=True))
    f = S.forcas_verticais(seg)
    fuste = _um(f, 'concreto_fuste')
    assert (fuste['V'], fuste['M']) == pytest.approx((20.25, 9.225), rel=REL)
    solo = _grupo(f, 'solo_talao')
    assert _soma(solo) == pytest.approx(68.04, rel=REL)
    assert _soma(solo, 'M') == pytest.approx(88.371, rel=REL)
    q = _um(f, 'sobrecarga_talao')
    assert (q['V'], q['x']) == pytest.approx((15., 1.25), rel=REL)


# ----------------------------------------------------------------------------- β > 0
def test_beta_10_cunha_do_terrapleno_e_ev():
    """[C] T1 com β = 10°: solo = retângulo 1,5·2,7 = 4,05 m² (72,9 kN/m em 1,25) + triângulo do
    terrapleno ½·1,5·(1,5·tg 10°) = 0,1983679 m² → 3,570621 kN/m em x = 0,5 + ⅔·1,5 = 1,5
    → V = 76,470621; M = 91,125 + 5,355932 = 96,480932.
    Sobrecarga em projeção horizontal (D-28): 10·1,5 = 15 em 1,25 (não estabilizante).
    Ev (Rankine no plano x = B, ω = β; Das cap. 8): Ka(30°, 10°) = 0,3495198;
    H' = 3 + 1,5·tg 10° = 3,2644905; E = Ka·(½·18·H'² + 10·H') = 44,933217;
    Ev = E·sen 10° = 7,8025712 em x = 2,0 → M = 15,605142."""
    f = S.forcas_verticais(_trecho(soil=dict(beta=10.)))
    solo = _grupo(f, 'solo_talao')
    assert _soma(solo) == pytest.approx(76.470621, rel=1e-6)
    assert _soma(solo, 'M') == pytest.approx(96.480932, rel=1e-6)
    q = _um(f, 'sobrecarga_talao')
    assert (q['V'], q['x']) == pytest.approx((15., 1.25), rel=REL)
    ev = _um(f, 'empuxo_vertical')
    assert (ev['V'], ev['x'], ev['M']) == pytest.approx((7.8025712, 2.0, 15.605142), rel=1e-6)
    assert ev['estabilizante'] is True


# ----------------------------------------------------------------------------- água
def test_na_no_topo_sem_drenagem_gamma_sat():
    """[C] T1 sem dreno no tardoz → NA de cálculo = h_solo (D-13): todo o solo sobre o talão
    saturado, peso TOTAL com γsat = 20 (a subpressão na base é do 4.4 — D-30):
    1,5·2,7·20 = 81,0 kN/m em x = 1,25."""
    f = S.forcas_verticais(_trecho(soil=dict(gamma_sat=20.), drainage=SEM_DRENO))
    solo = _grupo(f, 'solo_talao')
    assert _soma(solo) == pytest.approx(81.0, rel=REL)
    assert _soma(solo, 'M') == pytest.approx(81.0 * 1.25, rel=REL)
    assert all(s['gamma'] == 20. for s in solo)


def test_na_no_topo_com_beta_satura_a_cunha():
    """[C] β = 10°, sem dreno: NA acompanha o terrapleno (como no empuxo, D-29) — a cunha do
    terrapleno também é saturada: (4,05 + 0,1983679)·20 = 84,967357 kN/m."""
    f = S.forcas_verticais(_trecho(soil=dict(gamma_sat=20., beta=10.), drainage=SEM_DRENO))
    assert _soma(_grupo(f, 'solo_talao')) == pytest.approx(84.967357, rel=1e-6)


def test_na_intermediario():
    """[C] T1 com drenagem eficaz e NA = 1,0 m: abaixo (0,3 a 1,0) 1,5·0,7·20 = 21,0 em
    (1,25; 0,65); acima (1,0 a 3,0) 1,5·2,0·18 = 54,0 em (1,25; 2,0). Total 75,0."""
    f = S.forcas_verticais(_trecho(soil=dict(gamma_sat=20., water_level=1.)))
    solo = sorted(_grupo(f, 'solo_talao'), key=lambda s: s['y'])
    assert [(s['V'], s['x'], s['y']) for s in solo] == [
        pytest.approx((21.0, 1.25, .65), rel=REL), pytest.approx((54.0, 1.25, 2.0), rel=REL)]


def test_sem_gamma_sat_com_na_de_calculo_erro():
    seg = _trecho(drainage=SEM_DRENO)
    with pytest.raises(ValueError, match='γsat'):
        S.forcas_verticais(seg)


# ----------------------------------------------------------------------------- camadas
CAMADAS = [dict(thickness=1., gamma=16., gamma_sat=19., phi=30.),
           dict(thickness=2., gamma=19., gamma_sat=21., phi=32.)]


def test_duas_camadas():
    """[C] T1 (h_solo = 3) com camadas 1,0 m (γ = 16) sobre 2,0 m (γ = 19): interface em y = 2,0.
    camada 1: 1,5·1,0·16 = 24,0 em (1,25; 2,5); camada 2: 1,5·(2,0 − 0,3)·19 = 48,45 em
    (1,25; 1,15). Total 72,45; M = 72,45·1,25 = 90,5625."""
    f = S.forcas_verticais(_trecho(soil=dict(layers=CAMADAS)))
    solo = sorted(_grupo(f, 'solo_talao'), key=lambda s: -s['y'])
    assert [(s['V'], s['y'], s['gamma']) for s in solo] == [
        pytest.approx((24.0, 2.5, 16.), rel=REL), pytest.approx((48.45, 1.15, 19.), rel=REL)]
    assert _soma(solo, 'M') == pytest.approx(90.5625, rel=REL)


def test_camadas_com_beta_e_na():
    """[C] mesmas camadas, β = 10°, drenagem eficaz e NA = 1,0: a cunha do terrapleno (acima de
    h_solo) pertence à 1ª camada (D-29): 24,0 + 0,1983679·16 = 27,173886;
    camada 2 acima do NA (1,0 a 2,0): 1,5·1,0·19 = 28,5; abaixo do NA (0,3 a 1,0) com γsat:
    1,5·0,7·21 = 22,05. Total 77,723886."""
    f = S.forcas_verticais(_trecho(soil=dict(layers=CAMADAS, beta=10., gamma_sat=20.,
                                             water_level=1.)))
    solo = sorted(_grupo(f, 'solo_talao'), key=lambda s: -s['y'])
    assert [s['V'] for s in solo] == pytest.approx([27.173886, 28.5, 22.05], rel=1e-6)
    assert _soma(solo) == pytest.approx(77.723886, rel=1e-6)


# ----------------------------------------------------------------------------- dente, ponta
def test_dente_incluido_e_solo_da_ponta_desprezado():
    """[C] dente 0,30 × 0,30 em x = 0,30: 0,09·25 = 2,25 kN/m em (0,45; −0,15) — estabilizante.
    Solo à frente h_frente = 1,0: [0; 0,3]×[0,3; 1,0] = 0,21·18 = 3,78 kN/m em 0,15 — listado,
    desprezado (D-10)."""
    seg = _trecho(section=dict(key=dict(enabled=True, width=.3, height=.3, position=.3)),
                  soil=dict(h_front=1.))
    f = S.forcas_verticais(seg)
    d = _um(f, 'concreto_dente')
    assert (d['V'], d['x'], d['y']) == pytest.approx((2.25, .45, -.15), rel=REL)
    assert d['estabilizante']
    p = _um(f, 'solo_ponta')
    assert (p['V'], p['x']) == pytest.approx((3.78, .15), rel=REL)
    assert p['uso'] == S.USO_DESPREZADO and not p['estabilizante']
    assert S.resumo(f)['V_estab'] == pytest.approx(101.4 + 2.25, rel=REL)
    assert S.resumo(f)['V_desprezado'] == pytest.approx(3.78, rel=REL)


def test_empuxo_passado_e_reaproveitado():
    seg = _trecho(soil=dict(beta=10.))
    emp = E.empuxo_trecho(seg)
    assert S.forcas_verticais(seg, emp) == S.forcas_verticais(seg)


def test_nao_altera_o_trecho():
    seg = _trecho(soil=dict(layers=CAMADAS, beta=5.))
    antes = repr(seg)
    S.forcas_verticais(seg)
    assert repr(seg) == antes
