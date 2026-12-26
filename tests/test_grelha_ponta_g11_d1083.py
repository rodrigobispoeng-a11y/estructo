"""D-1083 (06/12/2026, achado A2 do CT-D4): ponta plastificada G13 na barra de laje maciça que apoia na face do pilar
pelo apoio independente G11.

Medido no .GRE e no .RSX do Piso 1 do EST-CT-D4-P2 (TQS V26.8.42; números só no pacote privado): a linha da laje
lisa maciça de 20 cm que chega à face do pilar de borda (P2, P3, P4, 30 × 30 com a viga de borda 15 × 50) para na face,
com uma barra de 0,01 m de inércia à flexão dividida por 40 (a «barra de comprimento pequeno» do CRITGRE.DAT, G13)
entre a face e a malha, e o apoio G11 da face. O salto de giro medido na ponta do P2 é o da barra de I/40 (1,145·10⁻⁴
rad lido × 1,15·10⁻⁴ pela conta M·c/(E·I/40)). Sem a ponta, o Estructo levava ao pilar 1,22 vez o momento do TQS e o
lance 2 dos pilares de borda saía 1,31 a 1,57 vez o do TQS. Na nervurada (Piso 2) a nervura e a faixa maciça de
borda que apoiam pelo G11 não têm a ponta: a regra vale só para a laje maciça.

Caso à mão: o da grelha do pavimento (tests/test_grelha_pavimento.py), laje maciça 4,00 × 2,50 m de 12 cm, vigas
20 × 50 no contorno, malha de 0,50 m, e o P5 40 × 40 em (1,5; 0), no meio da V1. A faixa da V1 alcança a linha até
y = 0,10 + 0,02 (meia largura + folga); a face do P5 fica em y = 0,20, então a linha x = 1,5 apoia no P5 pelo G11 em
(1,5; 0,20) e não na viga.
"""
import pytest

from estructo.analitico import cargas
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _caso, _gerar, _no_em, _pilar

FACE = (1.5, 0.20)
PONTA = (1.5, 0.21)       # 0,01 m (grelha_comprimento_plastificado_pilar) para dentro da laje
ANTES = (1.5, 0.50)       # o primeiro cruzamento da malha de 0,50 m


def _p5(*criterios):
    proj, ed, cob, laje = _caso(espacamento=0.5)
    fund = ed.pavimentos[0]
    p5 = _pilar(ed, "P5", 1.5, 0.0, fund, fund, b=0.40, h=0.40)
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in criterios]
    return proj, ed, cob, laje, p5


def _barra(s, a, b):
    (na,), (nb,) = _no_em(s, *a), _no_em(s, *b)
    (barra,) = [x for x in s.barras if {x.no_i, x.no_j} == {na.id, nb.id}]
    return barra


def test_barra_maciça_no_g11_ganha_a_ponta_de_1_cm_com_i_sobre_40():
    """A linha x = 1,5 termina na face do P5 com o apoio G11 em (1,5; 0,20); o gerador põe o nó a 1 cm, (1,5; 0,21), e a
    barra da face até ele tem a flexão dividida por 40 (G13): fatores (1; 1/40; 1/40) e a torção do G1 (1/6), como a
    ponta do pilar sem viga (D-1071). A barra seguinte, de 0,21 a 0,50, fica inteira (fatores 1; 1/6)."""
    proj, ed, cob, _laje, p5 = _p5()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    (face,) = _no_em(s, *FACE)
    (v,) = [v for v in s.vinculos if v.no == face.id]
    assert v.origem[0].elemento_id == p5.id and "G11" in v.mola_regra.regra
    assert _barra(s, FACE, PONTA).modificadores[0][1] == pytest.approx((1.0, 1 / 40, 1 / 40, 1 / 6))
    assert _barra(s, PONTA, ANTES).modificadores[0][1] == pytest.approx((1.0, 1.0, 1.0, 1 / 6))


def test_sem_o_criterio_a_barra_vai_inteira_ate_a_face():
    """`grelha_ponta_plastificada_pilar_g11` = 0 (a regra anterior): sem nó em 0,21; a barra de 0,50 à face tem os
    fatores 1 (torção 1/6)."""
    proj, ed, cob, _laje, _p5_ = _p5(("grelha_ponta_plastificada_pilar_g11", 0.0))
    s = _gerar(proj, ed, cob)
    assert not _no_em(s, *PONTA)
    assert _barra(s, FACE, ANTES).modificadores[0][1] == pytest.approx((1.0, 1.0, 1.0, 1 / 6))


def test_salto_de_giro_na_ponta_e_o_da_barra_de_i_sobre_40():
    """Conferência mecânica, a mesma que foi feita no .RSX do TQS: na barra de 0,01 m o momento é quase constante, e o
    salto de giro entre as pontas é Δθ = M·c / (E·I/40) (flexibilidade da barra sob momento constante; Ghali, Neville e
    Brown, *Structural Analysis*, 6.ª ed., cap. 6), com M a média dos momentos das pontas (solver), c = 0,01 m,
    E do material (solver), I = b·h³/12 com b a largura tributária da barra e h = 0,12. Sem a ponta, o momento na face
    é maior (a ponta flexível alivia o engaste elástico do G11), que é o efeito medido no CT-D4."""
    proj, ed, cob, _laje, _p = _p5()
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    r = ss.resolver_snapshot(g, "PP")
    b = _barra(g, FACE, PONTA)
    (face,), (ponta,) = _no_em(g, *FACE), _no_em(g, *PONTA)
    e = r.modulos["C30"][0]
    i_barra = b.largura_tributaria * 0.12 ** 3 / 12.0
    esf = r.esforcos[b.id]
    m = (abs(esf[4]) + abs(esf[10])) / 2.0                 # flexão nas duas pontas (eixo local y)
    rx_face, rx_ponta = r.deslocamentos[face.id][3], r.deslocamentos[ponta.id][3]
    assert m > 1e-3                                         # a ponta trabalha: o teste não é trivial
    assert abs(rx_ponta - rx_face) == pytest.approx(m * 0.01 / (e * i_barra / 40.0), rel=0.02)
    m_com = abs(esf[4]) if b.no_i == face.id else abs(esf[10])
    proj, ed, cob, _laje, _p = _p5(("grelha_ponta_plastificada_pilar_g11", 0.0))
    g0 = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    r0 = ss.resolver_snapshot(g0, "PP")
    b0 = _barra(g0, FACE, ANTES)
    (face0,) = _no_em(g0, *FACE)
    m_sem = abs(r0.esforcos[b0.id][4]) if b0.no_i == face0.id else abs(r0.esforcos[b0.id][10])
    assert m_sem > m_com


def test_nervurada_nao_ganha_a_ponta_no_g11():
    """Na nervurada a regra não vale (Piso 2 do EST-CT-D4-P2: nervura e faixa de borda sem a ponta no G11):
    `macico_na_face` é falso fora da laje maciça."""
    from estructo.analitico import grelha
    proj, ed, cob, _laje, _p = _p5()
    gerador = grelha._Gerador(proj, ed, cob.id, 1)
    gerador._nerv = None
    assert gerador.macico_na_face(None, FACE, "y", 1.5)
    gerador._nerv = {"capiteis": [], "trelicada": None}
    assert not gerador.macico_na_face(None, FACE, "y", 1.5)


def test_puncao_le_a_direcao_da_faixa():
    """Posições iguais em direções diferentes dividem a marca (`armacao.Faixa.direcao`): a punção conta a faixa pela
    direção dela. Oráculo à mão: posição «x» com uma faixa em y de y = 3 a 7 m (cobre o pilar de 4,85 a 5,15 com folga)
    é barra de cima em y sobre o pilar e não em x."""
    from estructo.lajes import armacao as am
    from estructo.lajes import dimensionamento as ldm
    from estructo.puncao import do_modelo as pdm
    f = am.Faixa([(5.0, 3.0), (5.0, 7.0)], (4.4, 5.0), (5.6, 5.0), 13, "", "y", "P7:y:4.375")
    p = am.PosicaoLaje(1, ldm.NEGATIVA_PILAR, ldm.SUPERIOR, "x", 16.0, 0.10, [0, 400, 0], [f])
    assert pdm.barras_de_cima_sobre([p], "y", 4.40, 5.60) == [(p, f)]
    assert pdm.barras_de_cima_sobre([p], "x", 4.40, 5.60) == []
