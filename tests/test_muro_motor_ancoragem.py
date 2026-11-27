"""Item 4.7: ancoragem fuste→base, ganchos, traspasse e cortes de barras no fuste
(murocalc/ancoragem.py) — NBR 6118:2026.

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar)

Notas de aula conferidas no PDF baixado do site do autor (wwwp.feb.unesp.br/pbastos):

[B-ANC] BASTOS, P. S. S. *Ancoragem e Emenda de Armaduras*. UNESP Bauru, mar./2024 (texto
  conforme a NBR 6118:2026):
  - item 3, p. 8: boa aderência (9.3.1) — inclinação > 45°; horizontais com h < 60 cm a no
    máximo 30 cm acima da face inferior; h ≥ 60 cm a no mínimo 30 cm abaixo da face superior.
  - item 4, p. 9: fbd = η1·η2·η3·fctd; η1 = 1,0 (CA-25 e CA-60), 2,25 (CA-50) (Tab. 8.2);
    o CA-60 do escritório é entalhado: η1 = 1,4 (Tab. 8.2, superfície entalhada; Eng. Rodrigo em 24/11/2026, D-572);
    η2 = 1,0 (boa) / 0,7 (má); η3 = 1,0 (Ø < 32) ou (132 − Ø)/100.
  - item 5.1, p. 10-11: ℓb = (Ø/4)·(fyd/fbd) ≥ 25Ø (Eq. 3); ℓb,nec = α·ℓb·As,calc/As,ef ≥ ℓb,mín
    (Eq. 4), α = 1,0 sem gancho / 0,7 com gancho e cobrimento no plano normal ≥ 3Ø; ℓb,mín =
    máx(0,3ℓb; 10Ø; 10 cm) (Eq. 5).
  - 5.2.3, p. 13-14: ganchos semicircular (ponta 2Ø), 45° (4Ø), ângulo reto (8Ø); Tabela 1
    (= Tab. 9.1): pino CA-25 4Ø/5Ø, CA-50 5Ø/8Ø, CA-60 6Ø/— (Ø < 20 / Ø ≥ 20 mm).
  - 6.1.1-6.1.2, p. 19-20: Tabela 3 (= Tab. 9.3) proporção máxima — alta aderência 100 % (uma
    camada) / 50 % (mais de uma); lisa Ø < 16: 50 % estático, 25 % dinâmico; Ø ≥ 16: 25 %.
    ℓ0t = α0t·ℓb,nec ≥ ℓ0t,mín = máx(0,3·α0t·ℓb; 15Ø; 20 cm) (Eq. 6-7); Tabela 4 (= Tab. 9.4):
    α0t = 1,2 (≤ 20 %), 1,4 (25 %), 1,6 (33 %), 1,8 (50 %), 2,0 (> 50 %).
  - Tabela A-1, p. 25: ℓb (cm) CA-50, γc = 1,4, γs = 1,15, As,ef = As,calc, colunas "Sem"/"Com"
    gancho, linha de cima má aderência, de baixo boa (valores transcritos em TAB_A1 abaixo).
    A tabela está arredondada ao cm. Na coluna C50 ela NÃO aplica o ℓb ≥ 25Ø da Eq. 3 (ex.: Ø10
    boa = 24 cm < 25 cm) — por isso só C20 a C45 são usados como oráculo (D-36).
[B-VIG] BASTOS, P. S. S. *Vigas de Concreto Armado — Dimensionamento, Flecha e Fissuração*.
  UNESP Bauru, abr./2024:
  - 13.2, p. 30-31: 18.3.2.3.1 — ancoragem a partir do ponto A do diagrama RSd = MSd/z decalado
    de aℓ; prolongar ≥ 10Ø além de B; nunca menos que ℓb,nec.
  - 19.11.1, p. 99-100 (pilar P1): C30, CA-50, Ø12,5, boa aderência: ℓb = 42 cm (tabela);
    ℓb,nec = 42·2,16/2,50 = 36,3 cm; ℓb,mín = máx(0,3·42 = 12,6; 12,5; 10) = 12,6 cm; com gancho
    0,7·36,3 = 25,4 cm.
  - 21.10.1, p. 154-155 (pilar P1): C45, CA-50, Ø16, boa: ℓb = 41 cm; ℓb,nec = 41·3,02/4,00 =
    31,0 cm; ℓb,mín = máx(12,3; 16,0; 10) = 16,0 cm.
[B-LAJ] BASTOS, P. S. S. *Lajes de Concreto*. UNESP Bauru, out./2023, 3.11.2.1, p. 31-32
  (citando a NBR 6118:2026, 19.4.1): "A distribuição dessa armadura ao longo da laje deve
  respeitar o prescrito em 18.3.2.3.1, considerando para aℓ o valor 1,5d."

Cálculos manuais (aritmética de calculadora, sem o pacote):

[M-B] Base comum (C30, CA-50, γc 1,4, γs 1,15, boa aderência):
    fctm = 0,3·30^(2/3) = 2,89647 MPa; fctd = 0,7·2,89647/1,4 = 1,44823 MPa;
    fbd = 2,25·1·1·1,44823 = 3,25853 MPa; fyd = 434,783 MPa; ℓb/Ø = 434,783/(4·3,25853) = 33,357
    → Ø10: ℓb = 0,33357 m; Ø12,5: 0,41697 m; Ø16: 0,53372 m (todos > 25Ø).
[M-T1] Ancoragem na base, T1 do example() (h = 0,30; B = 2,0; a = 0,30; t = 0,20; c_solo 0,05;
    c_livre 0,03; Ø10 c/15 no fuste e na base inferior; distribuição Ø6,3), L-INT:
    pé sobre a malha inferior: y_pé = 0,05 + 0,0063 + 0,010 + 0,005 = 0,0713 m;
    gancho a 90°, D = 5Ø = 50 mm (Tab. 9.1), raio do eixo r = 25 + 5 = 30 mm;
    ℓv = 0,30 − 0,0713 − 0,030 = 0,1987 m;
    As,calc/As,ef = 7,932/5,236 = 1,515 (Md 44,5662 com γ do empuxo 1,4 — D-34) → limitada a 1
    (a barra não ancora mais que As·fyd);
    (a) gancho: cobrimento normal = mín(0,05; 0,03) = 0,03 ≥ 3Ø = 0,03 → α = 0,7:
        ℓb,nec = 0,7·0,33357 = 0,23350 m > ℓv = 0,1987 → o gancho sozinho não basta;
    (b) pé: ℓb,nec (α = 1) = 0,33357 → pé = máx(8Ø = 0,08; 0,33357 − 0,1987) = 0,13487 m;
        x da barra = 0,50 − 0,05 − 0,0063 − 0,005 = 0,4387; pé disponível até B − c =
        1,95 − (0,4387 + 0,030) = 1,4813 m ≥ 0,13487 → ATENDE (pé para o talão).
[M-T1b] T1 com Ø12,5 c/10 no fuste (As,ef = 12,272 cm²/m): d = 0,20 − 0,05 − 0,0063 − 0,00625 =
    0,13745 m; Md = 44,5662 (ELU do 4.5, γ do empuxo 1,4 — D-34, decisão do engenheiro em
    2026-10-22); σcd = 18,2143 MPa;
    y = 0,13745 − √(0,0188925 − 2·44,5662/18214,3) = 0,13745 − √0,0139990 = 0,019133 m;
    As = 44,5662/(434.783·(0,13745 − 0,0095664)) = 8,0153 cm²/m (> As,mín 3,0);
    razão = 8,0153/12,2718 = 0,65314; ℓb,nec (α = 1) = 0,41697·0,65314 = 0,27234 m;
    D = 62,5 mm, r = 31,25 + 6,25 = 37,5 mm; ℓv = 0,30 − (0,05 + 0,0063 + 0,010 + 0,00625) −
    0,0375 = 0,18995 m; cobrimento 0,03 < 3Ø = 0,0375 → α = 1 → (a) 0,27234 > ℓv;
    (b) pé = máx(8Ø = 0,10; 0,27234 − 0,18995 = 0,08239) = 0,10 m.
    Arranque (100 % emendado, α0t = 2,0): ℓ0t = 2·0,27234 = 0,54468 m ≥ máx(0,3·2·0,41697 =
    0,25018; 15Ø = 0,1875; 0,20) → 0,54468 m.
    Arranque do T1 (Ø10, razão 1): ℓ0t = 2·0,33357 = 0,66715 m; armadura transversal
    (9.5.2.4.1, proporção ≥ 25 %): Ast/2 = π·1,0²/8 = 0,3927 cm² por terço extremo; terço =
    0,22238 m → ⌊0,22238/0,20⌋ = 1 barra Ø6,3 = 0,3117 cm² < 0,3927 → NÃO ATENDE.
    Com proporção 50 % e distribuição Ø8 c/10: α0t = 1,8, ℓ0t = 0,60043 m; terço 0,20014 m →
    2 barras Ø8 = 1,0053 cm² ≥ 0,3927; distância livre entre emendas 0,15 − 0,02 = 0,13 ≥ 10Ø
    = 0,10 → ATENDE.
[M-CORTE] Corte das barras no T1 com Ø12,5 c/10 (metade alternada; longas Ø12,5 c/20 =
    6,1359 cm²/m, s = 20 cm ≤ mín(20; 2·20) cm):
    M(y) de ELU no fuste (Ka = 1/3, γ = 18, q = 10, γ empuxo 1,4 — D-34, γq 1,4), s = 3 − y
    (prof. a partir do topo): M = 1,4·Ka·γ·s³/6 + 1,4·Ka·q·s²/2 = 1,4·s³ + (7/3)·s² (cúbico).
    aℓ = 1,5·d = 1,5·0,13745 = 0,206175 m (19.4.1).
    Momento resistido pelas longas (flexão simples): R = 6,1359e-4·434.783 = 266,78 kN;
    y = 266,78/18214,3 = 0,014647; M_long = 266,78·(0,13745 − 0,0073234) = 34,7151 kN·m/m.
    1,4s³ + (7/3)s² = 34,7151 → (Newton, partindo de s = 2,4) s = 2,45329 (confere:
    1,4·14,7654 = 20,6716 + (7/3)·6,01863 = 14,0435 → 34,7151) →
    y' = 0,54671 m; B = y' + aℓ = 0,75289 m. As,mín = 0,15 %·20 = 3,0 ≤ 6,136: não governa.
    Todas as barras (12,272 cm²): M = 533,57·(0,13745 − 0,014647) = 65,52 > M(engaste) =
    44,57 → não há cruzamento → A = topo da base, y = 0,30.
    ℓb,nec da curta (reta, razão 1) = 0,41697: A + ℓb,nec = 0,71697; B + 10Ø = 0,87789 →
    fim = 0,87789 m → curta = 0,57789 m acima do topo da base; longa = 3,00 − 0,30 − 0,03
    (cobrimento do topo) = 2,67 m.
    Conferências acima do corte (só longas), s = 3 − 0,87789 = 2,12211:
    VRd1 = 362,06·(1,6 − 0,13745)·(1,2 + 40·0,0044641)·0,13745 = 100,34 kN/m ≥ V =
    1,4·3·s² + 1,4·(10/3)·s = 18,9141 + 9,9032 = 28,82 kN/m;
    frequente M = s³ + 0,7·(5/3)·s² = 9,5566 + 5,2540 = 14,811 kN·m/m → estádio II das longas
    (αe·As = 15·6,1359e-4 = 9,2039e-3 m²; x = 0,041932 m) → σs = 14,811/(6,1359e-4·
    (0,13745 − 0,013977)) = 195,5 MPa; wk = mín(0,084; 0,414) = 0,084 mm ≤ 0,3 → o corte fica
    em 0,87789.
    T1 original (Ø10 c/15): longas a 30 cm > 20 cm (20.1) → sem corte.
[M-EXT] L-EXT, B = 0,50, a = 0,30, t = 0,20, h = 0,30, Ø16 c/15 no fuste, razão imposta 1:
    ℓb = 0,53372; D = 80 mm; r = 48 mm; ℓv = 0,30 − (0,05 + 0,0063 + 0,010 + 0,008) − 0,048 =
    0,1777 m; pé = 0,53372 − 0,1777 = 0,35602 m; x da barra = 0,50 − 0,05 − 0,0063 − 0,008 =
    0,4357; pé disponível para a ponta = 0,4357 − 0,048 − 0,05 = 0,3377 m < 0,35602 → NÃO ATENDE.
[M-H] Curva que não cabe: Ø20 (D = 8Ø = 160 mm, r = 90 mm), h = 0,15: ℓv = 0,15 − (0,05 +
    0,0063 + 0,010 + 0,010) − 0,090 = −0,0163 < 0 → NÃO ATENDE.
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import ancoragem as A
from estructo.fundacoes.muros.motor import dimensionamento as D
from estructo.fundacoes.muros.motor import esforcos as E
from estructo.fundacoes.muros.motor import trecho as P

# item 8.61: os oráculos à mão deste arquivo usam os padrões de trecho anteriores (cobrimento de 50 mm, sem solo à frente)
pytestmark = pytest.mark.usefixtures('padroes_antes_861')


TOL = 0.02

# [B-ANC] Tabela A-1, p. 25 — CA-50: Ø → (má: C20..C45 sem/com, boa: C20..C45 sem/com), em cm
FCK_A1 = (20., 25., 30., 35., 40., 45.)
TAB_A1 = {
    6.3: ('39 28 34 24 30 21 27 19 25 17 23 16', '28 19 24 17 21 15 19 13 17 12 16 11'),
    8.: ('50 35 43 30 38 27 34 24 31 22 29 20', '35 24 30 21 27 19 24 17 22 15 20 14'),
    10.: ('62 44 54 38 48 33 43 30 39 28 36 25', '44 31 38 26 33 23 30 21 28 19 25 18'),
    12.5: ('78 55 67 47 60 42 54 38 49 34 45 32', '55 38 47 33 42 29 38 26 34 24 32 22'),
    16.: ('100 70 86 60 76 53 69 48 63 44 58 41', '70 49 60 42 53 37 48 34 44 31 41 29'),
    20.: ('125 87 108 75 95 67 86 60 79 55 73 51', '87 61 75 53 67 47 60 42 55 39 51 36'),
    25.: ('156 109 135 94 119 83 108 75 98 69 91 64', '109 76 94 66 83 58 75 53 69 48 64 45'),
}


def _t1():
    return P.validate(P.example())['segments'][0]


def _trecho(**mods):
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria', 'materials', 'foundation', 'reinforcement'):
        s[bloco].update(mods.pop(bloco, {}))
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


def _check(res, verificacao):
    for c in res['checks']:
        if c['verificacao'] == verificacao:
            return c
    raise AssertionError(f'check {verificacao} ausente: '
                         f"{[c['verificacao'] for c in res['checks']]}")


# ============================================================ fbd, ℓb, ℓb,nec — livro
def test_coeficientes_eta_bastos_p9():
    assert A.eta2(True) == 1.0 and A.eta2(False) == 0.7
    assert A.eta3(25.) == 1.0 and A.eta3(32.) == pytest.approx(1.0)
    assert A.eta3(40.) == pytest.approx(0.92)
    f = D.fctd(30., 1.4)
    assert A.fbd(30., 1.4, 500., 10.) == pytest.approx(2.25 * f)
    assert A.fbd(30., 1.4, 600., 10.) == pytest.approx(1.4 * f)      # CA-60 entalhado (D-572)
    assert A.fbd(30., 1.4, 250., 10.) == pytest.approx(1.0 * f)
    assert A.fbd(30., 1.4, 500., 10., boa=False) == pytest.approx(0.7 * 2.25 * f)
    # [M-B]
    assert A.fbd(30., 1.4, 500., 10.) == pytest.approx(3.25853, rel=1e-4)


@pytest.mark.parametrize('phi', sorted(TAB_A1))
def test_tabela_a1_bastos(phi):
    """[B-ANC] Tabela A-1 (C20 a C45): ℓb sem gancho e α·ℓb com gancho (α = 0,7, As,calc =
    As,ef), boa e má aderência. Tabela arredondada ao cm: diferença ≤ 2 % nos valores ≥ 25 cm e
    ≤ 0,5 cm (arredondamento) nos menores."""
    ma, boa = TAB_A1[phi]
    for b, linha in ((False, ma), (True, boa)):
        v = [float(x) for x in linha.split()]
        for i, fck in enumerate(FCK_A1):
            lb = A.lb_basico(phi, fck, 500., 1.4, 1.15, boa=b)
            com = A.lb_necessario(lb, phi, 0.7, 1.)
            for calc, tab in ((lb * 100, v[2 * i]), (com * 100, v[2 * i + 1])):
                if tab >= 25.:
                    assert abs(calc - tab) / tab <= TOL, (phi, fck, b, calc, tab)
                else:
                    assert abs(calc - tab) <= 0.5 + 1e-6, (phi, fck, b, calc, tab)


def test_lb_minimo_25phi():
    # 9.4.2.4: ℓb ≥ 25Ø (C50, Ø10, boa: (Ø/4)·fyd/fbd = 23,7 cm → 25 cm)
    assert A.lb_basico(10., 50., 500., 1.4, 1.15) == pytest.approx(0.25)


def test_bastos_vigas_p99_c30_phi125():
    """[B-VIG] 19.11.1, p. 99-100."""
    lb = A.lb_basico(12.5, 30., 500., 1.4, 1.15, boa=True)
    assert lb * 100 == pytest.approx(42., rel=TOL)
    nec = A.lb_necessario(lb, 12.5, 1., 2.16 / 2.50)
    assert nec * 100 == pytest.approx(36.3, rel=TOL)
    assert A.lb_minimo(lb, 12.5) * 100 == pytest.approx(12.6, rel=TOL)
    assert A.lb_necessario(lb, 12.5, 0.7, 2.16 / 2.50) * 100 == pytest.approx(25.4, rel=TOL)


def test_bastos_vigas_p154_c45_phi16():
    """[B-VIG] 21.10.1, p. 154-155."""
    lb = A.lb_basico(16., 45., 500., 1.4, 1.15, boa=True)
    assert lb * 100 == pytest.approx(41., rel=TOL)
    assert A.lb_necessario(lb, 16., 1., 3.02 / 4.00) * 100 == pytest.approx(31.0, rel=TOL)
    assert A.lb_minimo(lb, 16.) * 100 == pytest.approx(16.0, rel=1e-9)


def test_lb_nec_razao_limitada_e_minimo():
    lb = 0.33357
    assert A.lb_necessario(lb, 10., 1., 1.587) == pytest.approx(lb)       # limitada a 1
    # ℓb,mín = máx(0,3·0,33357 = 0,100071; 10Ø = 0,10; 0,10) = 0,100071 m
    assert A.lb_necessario(lb, 10., 1., 0.05) == pytest.approx(0.100071)
    assert A.alfa_gancho(0.03, 10.) == 0.7 and A.alfa_gancho(0.03, 12.5) == 1.0


# ============================================================ aderência, ganchos, emendas
def test_boa_aderencia_9_3_1():
    assert A.boa_aderencia(90.) and A.boa_aderencia(46.)
    assert A.boa_aderencia(0., 0.30, 0.50) and not A.boa_aderencia(0., 0.31, 0.50)
    assert A.boa_aderencia(0., 0.40, 0.70) and not A.boa_aderencia(0., 0.41, 0.70)
    assert not A.boa_aderencia(0.)          # posição desconhecida: má


def test_pino_e_ganchos_tab_9_1():
    assert A.pino_dobramento(10., 250.) == pytest.approx(0.040)
    assert A.pino_dobramento(20., 250.) == pytest.approx(0.100)
    assert A.pino_dobramento(16., 500.) == pytest.approx(0.080)
    assert A.pino_dobramento(20., 500.) == pytest.approx(0.160)
    assert A.pino_dobramento(8., 600.) == pytest.approx(0.048)
    assert A.pino_dobramento(20., 600.) is None
    assert A.ponta_reta_gancho(10., 'semicircular') == pytest.approx(0.02)
    assert A.ponta_reta_gancho(10., '45') == pytest.approx(0.04)
    assert A.ponta_reta_gancho(10., '90') == pytest.approx(0.08)
    g = A.gancho_90(10., 500.)
    assert g['raio_eixo'] == pytest.approx(0.030) and g['perna_externa'] == pytest.approx(0.115)
    assert g['arco'] == pytest.approx(math.pi / 2 * 0.030)


def test_alfa_0t_e_proporcao_tab_9_3_9_4():
    assert [A.alfa_0t(p) for p in (0.2, 0.25, 1 / 3, 0.5, 0.51, 1.0)] == \
        [1.2, 1.4, 1.6, 1.8, 2.0, 2.0]
    assert A.alfa_0t(0.30) == 1.6                      # intermediária → coluna superior
    assert A.proporcao_maxima_emendas(500., 10.) == 1.0
    assert A.proporcao_maxima_emendas(500., 10., uma_camada=False) == 0.5
    assert A.proporcao_maxima_emendas(250., 10.) == 0.5
    assert A.proporcao_maxima_emendas(250., 10., dinamico=True) == 0.25
    assert A.proporcao_maxima_emendas(250., 16.) == 0.25
    t = A.traspasse_tracao(0.41697, 0.28539, 12.5, 1.0)       # [M-T1b]
    assert t['alfa_0t'] == 2.0 and t['l0t'] == pytest.approx(0.57078, rel=1e-4)
    assert t['l0t_min'] == pytest.approx(0.25018, rel=1e-4)
    t = A.traspasse_tracao(0.10, 0.05, 10., 0.2)               # mínimo de 20 cm
    assert t['l0t'] == pytest.approx(0.20)


def test_decalagem_laje_19_4_1():
    """[B-LAJ] 3.11.2.1: aℓ = 1,5d."""
    assert A.decalagem_laje(0.13745) == pytest.approx(0.206175)


# ============================================================ ancoragem fuste → base
def test_t1_ancoragem_pe_horizontal(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[M-T1]"""
    s = _t1()
    an = A.ancoragem_fuste_base(s)
    assert an['razao'] == pytest.approx(7.932 / 5.236, rel=1e-3) and an['razao_usada'] == 1.0
    assert an['boa'] is True
    assert an['lb'] == pytest.approx(0.33357, rel=1e-4)
    assert an['lv'] == pytest.approx(0.1987, abs=1e-6)
    assert an['alfa_gancho'] == 0.7
    assert an['lb_nec_gancho'] == pytest.approx(0.23350, rel=1e-4)
    assert an['forma'] == 'pe'
    assert an['pe'] == pytest.approx(0.13487, rel=1e-3)
    assert an['pe_disponivel'] == pytest.approx(1.4813, abs=1e-6)
    assert an['geometria']['lado_pe'] == 'talão'
    c = an['check']
    assert c['estado'] == D.ATENDE and 'talão' in c['detalhe']
    assert c['verificacao'] == 'Ancoragem fuste→base'


def test_t1_phi125_pe_minimo_8phi(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[M-T1b]"""
    s = _t1()
    s['reinforcement']['stem_soil'] = dict(diameter=12.5, spacing=0.10)
    an = A.ancoragem_fuste_base(s)
    assert an['razao'] == pytest.approx(0.65314, rel=1e-3)
    assert an['alfa_gancho'] == 1.0
    assert an['lb_nec_reto'] == pytest.approx(0.27234, rel=1e-3)
    assert an['lv'] == pytest.approx(0.18995, abs=1e-6)
    assert an['pe'] == pytest.approx(0.10)
    assert an['check']['estado'] == D.ATENDE


def test_gancho_basta_com_base_alta():
    # h = 0,60: ℓv = 0,60 − 0,0713 − 0,030 = 0,4987 ≥ 0,7·0,33357 → gancho padrão (8Ø)
    s = _trecho(section=dict(base_height=0.60))
    an = A.ancoragem_fuste_base(s, razao=1.)
    assert an['lv'] == pytest.approx(0.4987, abs=1e-6)
    assert an['forma'] == 'gancho' and an['pe'] == pytest.approx(0.08)
    assert an['check']['estado'] == D.ATENDE


def test_lext_pe_nao_cabe(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[M-EXT]"""
    s = _trecho(typology='L-EXT', section=dict(B=0.50, a=0.30),
                reinforcement=dict(stem_soil=dict(diameter=16., spacing=0.15)))
    an = A.ancoragem_fuste_base(s, razao=1.)
    assert an['geometria']['lado_pe'] == 'ponta'
    assert an['lv'] == pytest.approx(0.1777, abs=1e-6)
    assert an['pe'] == pytest.approx(0.35602, rel=1e-3)
    assert an['pe_disponivel'] == pytest.approx(0.3377, abs=1e-6)
    c = an['check']
    assert c['estado'] == D.NAO_ATENDE
    assert 'aumentar h' in c['detalhe'] and 'Ø menor' in c['detalhe']


def test_curva_nao_cabe_na_base():
    """[M-H]"""
    s = _trecho(section=dict(base_height=0.15),
                reinforcement=dict(stem_soil=dict(diameter=20., spacing=0.15)))
    an = A.ancoragem_fuste_base(s, razao=1.)
    assert an['lv'] == pytest.approx(-0.0163, abs=1e-6)
    assert an['check']['estado'] == D.NAO_ATENDE
    assert 'não cabe' in an['check']['detalhe']


def test_ca25_nao_verificado():
    s = _trecho(materials=dict(fyk=250.))
    an = A.ancoragem_fuste_base(s)
    assert an['check']['estado'] == D.NAO_VERIFICADO and 'CA-25' in an['check']['detalhe']


def test_ma_aderencia_imposta_aumenta_lb():
    s = _t1()
    a1 = A.ancoragem_fuste_base(s, razao=1.)
    a2 = A.ancoragem_fuste_base(s, razao=1., boa=False)
    assert a2['lb'] == pytest.approx(a1['lb'] / 0.7)


# ============================================================ arranque + traspasse
def test_arranque_t1_transversal_insuficiente(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[M-T1b] arranque do T1 (Ø10): ℓ0t = 66,7 cm; 1 barra Ø6,3 por terço < Ast/2."""
    s = _t1()
    an = A.ancoragem_fuste_base(s)
    ar = A.emenda_arranque(s, an)
    assert ar['alfa_0t'] == 2.0 and ar['l0t'] == pytest.approx(0.66715, rel=1e-4)
    assert ar['armadura_transversal'] == pytest.approx(math.pi * 0.0063 ** 2 / 4)
    assert ar['check']['estado'] == D.NAO_ATENDE


def test_arranque_meia_proporcao_atende():
    s = _trecho(reinforcement=dict(distribution=dict(diameter=8., spacing=0.10)))
    an = A.ancoragem_fuste_base(s, razao=1.)
    ar = A.emenda_arranque(s, an, proporcao=0.5)
    assert ar['alfa_0t'] == 1.8 and ar['l0t'] == pytest.approx(0.60043, rel=1e-4)
    assert ar['armadura_transversal'] == pytest.approx(2 * math.pi * 0.008 ** 2 / 4)
    assert ar['check']['estado'] == D.ATENDE


def test_arranque_proporcao_acima_da_tab_9_3():
    s = _trecho(materials=dict(fyk=600.),
                reinforcement=dict(stem_soil=dict(diameter=10., spacing=0.15)))
    an = A.ancoragem_fuste_base(s, razao=1.)
    ar = A.emenda_arranque(s, an, proporcao=1.0)
    assert ar['proporcao_max'] == 0.5
    assert ar['check']['estado'] == D.NAO_ATENDE and 'Tab. 9.3' in ar['check']['detalhe']


# ============================================================ cortes de barras
def test_corte_t1_phi125(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[M-CORTE] — M(y) cúbico do T1 resolvido à mão."""
    s = _t1()
    s['reinforcement']['stem_soil'] = dict(diameter=12.5, spacing=0.10)
    co = A.corte_barras_fuste(s)
    assert co['permitido'] is True
    assert co['a_l'] == pytest.approx(0.206175)
    assert co['As_longa'] * 1e4 == pytest.approx(6.1359, rel=1e-4)
    assert co['s_longa'] == pytest.approx(0.20)
    assert co['y_B'] == pytest.approx(0.75289, rel=1e-4)
    assert co['y_A'] == pytest.approx(0.30)
    assert co['y_fim'] == pytest.approx(0.87789, rel=1e-4)
    assert co['L_curta'] == pytest.approx(0.57789, rel=1e-4)
    assert co['L_longa'] == pytest.approx(2.67)


def test_corte_t1_original_espacamento():
    co = A.corte_barras_fuste(_t1())
    assert co['permitido'] is False and co['L_curta'] is None
    assert co['s_longa'] == pytest.approx(0.30) and '20.1' in co['motivo']


def test_corte_eleva_fim_quando_longas_nao_bastam_a_cortante(monkeypatch, arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """19.4.1: acima de y_fim − (d + ℓb,nec) só as longas contam em ρ1. VRd1 reduzido a 35 % por
    monkeypatch (T1, Ø12,5 c/10): VRd1,longas = 0,35·100,337 = 35,118 kN/m.
    γ do empuxo 1,4 (D-34): V(s) = 1,4·3·s² + 1,4·(10/3)·s = 4,2s² + 4,6667s = 35,118 →
    s = (−4,6667 + √(21,778 + 589,98))/8,4 = 2,38894 → y* = 0,61106 m; o fim das curtas
    precisa de y_fim ≥ y* + d + ℓb,nec = 0,61106 + 0,13745 + 0,41697 = 1,16548 m; a busca sobe
    de 0,87789 ([M-CORTE]) em passos de 1 cm → 0,87789 + 0,29 = 1,16789 m."""
    s = _t1()
    s['reinforcement']['stem_soil'] = dict(diameter=12.5, spacing=0.10)
    orig = D.vrd1_laje

    def fraco(*a, **k):
        r = dict(orig(*a, **k))
        r['VRd1'] *= 0.35
        return r
    monkeypatch.setattr(D, 'vrd1_laje', fraco)
    co = A.corte_barras_fuste(s)
    assert co['permitido'] is True
    assert co['y_regra'] == pytest.approx(0.87789, rel=1e-4)
    assert 1.16548 - 1e-3 <= co['y_fim'] <= 1.16548 + 0.01 + 1e-3
    assert co['y_fim'] == pytest.approx(1.16789, abs=2e-4)
    assert 'cortante' in co['motivo']


def test_corte_fuste_trapezoidal_consistente():
    s = _trecho(section=dict(tapered=True, t_top=0.20, t_base=0.35),
                reinforcement=dict(stem_soil=dict(diameter=12.5, spacing=0.10)))
    co = A.corte_barras_fuste(s)
    hb = s['section']['base_height']
    assert co['a_l'] == pytest.approx(1.5 * E.d_fuste(s, hb))
    if co['permitido']:
        assert hb <= co['y_B'] <= co['y_fim'] and 0 < co['L_curta'] < co['L_longa']


# ============================================================ integração
def test_dimensionar_trecho_padrao_continua(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    res = D.dimensionar_trecho(_t1())
    nomes = [c['verificacao'] for c in res['checks']]
    assert 'Ancoragem fuste→base' in nomes and 'Corte de barras' in nomes
    assert 'Emenda do arranque (traspasse)' not in nomes
    assert _check(res, 'Ancoragem fuste→base')['estado'] == D.ATENDE
    c = _check(res, 'Corte de barras')
    assert c['estado'] == D.ATENDE and c['informativo'] is True
    b = res['ancoragem']['barras']
    assert b['emenda'] == 'continua' and b['arranque'] is None
    assert b['longa'] == pytest.approx(2.67) and b['curta'] is None
    assert b['na_base']['pe'] == pytest.approx(0.13487, rel=1e-3)


def test_dimensionar_trecho_arranque(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    s = _t1()
    s['reinforcement']['stem_soil'] = dict(diameter=12.5, spacing=0.10)
    res = D.dimensionar_trecho(s, emenda_fuste='arranque')
    assert _check(res, 'Emenda do arranque (traspasse)')['l0t'] == pytest.approx(0.54468, rel=1e-3)
    b = res['ancoragem']['barras']
    assert b['arranque']['projecao'] == pytest.approx(0.54468, rel=1e-3)
    assert b['curta'] == pytest.approx(max(0.57789, 0.54468), rel=1e-4)


def test_emenda_invalida():
    with pytest.raises(ValueError):
        A.ancoragem_trecho(_t1(), emenda='solda')


def test_checks_tem_fonte_nbr():
    res = D.dimensionar_trecho(_t1(), emenda_fuste='arranque')
    for c in res['checks']:
        assert 'NBR' in c['fonte'] or 'D-3' in c['fonte']
        assert c['memoria']


def test_nao_importa_streamlit():
    src = open(A.__file__, encoding='utf-8').read()
    assert 'streamlit' not in src
