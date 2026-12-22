"""S.5d3 (D-190, 30/11/2026): grelha da laje treliçada como a do TQS V26, medida no .GRE da rodada S.5d da PONTE
(Piso 3 do edifício de teste do CT-D4 com a treliçada EPS lançada pela API; números na pasta privada):
- só as vigotas, sem barra transversal interna (a treliçada sem nervura de travamento);
- vigota T com a alma retangular de largura LNX = intereixo − largura do bloco (a de cima);
- torção da vigota dividida por 100;
- nas duas pontas da vigota, sobre a viga e na face do pilar, uma barra de 0,01 m com a flexão dividida por 200 (o
  «divisor especial plast laje treliçada» do NERVURA.DAT): a vigota fica quase biapoiada.

Caso: o do `test_grelha_trelicada_s5a` (laje 3,00 × 2,40, vigas 20 × 50 nos eixos, pilares 20 × 20 nos cantos, fôrma
de 12 cm, intereixo 42, enchimento 30 embaixo e 33 em cima, capa 4). Oráculos à mão:
- vigota: alma 0,42 − 0,33 = 0,09 × 0,12 e capa 0,42 × 0,04. A = 0,0108 + 0,0168 = 0,0276 m²;
  zc = (0,0108·0,06 + 0,0168·0,14)/0,0276 = 0,108696 m;
  I = 0,09·0,12³/12 + 0,0108·(0,108696 − 0,06)² + 0,42·0,04³/12 + 0,0168·(0,14 − 0,108696)² = 5,7273e-5 m⁴
  (no .GRE do TQS a vigota sai com 0,07 % a mais, arredondada a 4 algarismos);
- ponta sobre a V3 (eixo x = 0, face x = 0,10): trecho de 0,10 com 0,01 a I/200 e 0,09 a I; flexibilidades em série
  sob momento constante (Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed., cap. 6): I_eq/I = 0,10/(0,09 + 0,01·200)
  = 0,10/2,09 = 0,047847;
- pilar P1 de 60 × 60 no canto (faces x = 0,30 e y = 0,30): a vigota y = 0,21 chega à face x = 0,30 e ganha o nó a
  0,01 dela (x = 0,31); a barra 0,30–0,31 tem a flexão dividida por 200.
"""
import pytest

from estructo.modelo import Criterio
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos
from tests.test_grelha_trelicada_s5a import VIGOTAS, _barra_x, _caso, _linhas

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303", "plastifica_face_ao_eixo", "nervurada_plastifica_antes_d2300")      # D-377: o toco sobre a viga, face ao eixo


def test_so_as_vigotas_sem_transversal():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "x") == VIGOTAS
    assert _linhas(s, "y") == []


def test_transversal_volta_com_o_criterio():
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_trelicada_transversais", 1.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "y") == [round(0.35 * k, 6) for k in range(1, 9)]


def test_vigota_com_alma_retangular_e_torcao_por_100():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    vigota = next(b for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "x"
                  and abs(_pontos(s, b)[0][1] - 1.05) < 1e-6 and min(p[0] for p in _pontos(s, b)) > 0.5)
    sec = secoes[vigota.secao_id]
    zc = (0.0108 * 0.06 + 0.0168 * 0.14) / 0.0276
    i = 0.09 * 0.12 ** 3 / 12 + 0.0108 * (zc - 0.06) ** 2 + 0.42 * 0.04 ** 3 / 12 + 0.0168 * (0.14 - zc) ** 2
    assert i == pytest.approx(5.7273e-5, rel=1e-4)
    assert vigota.largura_tributaria == pytest.approx(0.42)
    assert sec.area == pytest.approx(0.0276, rel=1e-9) and sec.iy == pytest.approx(i, rel=1e-9)
    assert dict(vigota.modificadores)["grelha"][3] == pytest.approx(1 / 100)


def test_ponta_da_vigota_sobre_a_viga_com_divisor_200():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    toco = _barra_x(s, 1.05, 0.0, 0.1)
    assert dict(toco.modificadores)["grelha"][1] == pytest.approx(0.10 / (0.09 + 0.01 * 200), rel=1e-9)


def test_ponta_da_vigota_na_face_do_pilar():
    proj, ed, cob, _laje = _caso()
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    for lc in p1.lances:
        lc.b, lc.h = 0.60, 0.60
    s = _gerar(proj, ed, cob)
    ponta = _barra_x(s, 0.21, 0.3, 0.31)
    assert dict(ponta.modificadores)["grelha"][1] == pytest.approx(1 / 200)


def test_regra_geral_com_o_comprimento_zero():
    """`grelha_comprimento_plastificado_trelicada` = 0: a ponta segue o G12 geral (divisor 40, sem nó na face do pilar)."""
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_comprimento_plastificado_trelicada", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    toco = _barra_x(s, 1.05, 0.0, 0.1)
    assert dict(toco.modificadores)["grelha"][1] == pytest.approx(1 / 40)
