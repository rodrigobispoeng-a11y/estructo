"""S.5d4 (D-1057, 30/11/2026): faixa maciça de borda da treliçada com os blocos, como no .GRE do TQS V26 (Piso 3 do
EST-CT-D4-P3-TREL e sonda EST-SONDA-TRELICADA da rodada S.5d da PONTE; números na pasta privada):
- não há vigota por fora da fileira de blocos da ponta: a região da face da viga à fileira é maciça e vira linha(s) na
  direção das vigotas, com o retângulo largura × espessura total da laje;
- a região de largura w é dividida em n = ⌈w / (intereixo/2)⌉ faixas iguais (hipótese da D-1057, que reproduz as duas
  rodadas: a borda mais estreita que meio intereixo numa linha, a mais larga em duas);
- a ponta da faixa sobre a viga tem a barra de 0,01 m com a flexão dividida por 200 (critério
  `grelha_divisor_plastificacao_borda_trelicada`; VI.11z32, D-2360: o .GRE das duas rodadas dá I/200 — seção 12 do
  EST-CT-D4-P3-TREL, 2,731e-7 = 0,16 · 0,16³/12/200, e seção 5 da sonda, 2,261e-7 = 0,1325 · 0,16³/12/200 —, não I/20
  como a D-1057 tinha lido); a torção, a da vigota (÷ 100);
- a vigota vizinha da faixa fica com a T do intereixo (mesa 0,42), sem levar a sobra.

Caso: o do `test_grelha_trelicada_s5a` (laje 3,00 × 2,40, vigas 20 × 50 nos eixos: faces y = 0,10 e 2,30 e x = 0,10;
fôrma de 12 cm, intereixo 42, enchimento 30 embaixo e 33 em cima, capa 4) com 4 fileiras de blocos de 1,20 × 0,33
lançadas à mão: fileiras y 0,26–0,59, 0,68–1,01, 1,10–1,43 e 1,52–1,85 (nervura 0,09 entre elas). Oráculos à mão:
- vigotas entre as fileiras: y = 0,59 + 0,045 = 0,635; 1,055; 1,475;
- borda de baixo: w = 0,26 − 0,10 = 0,16 ≤ 0,21 → 1 linha em 0,18 de largura 0,16;
- borda de cima: w = 2,30 − 1,85 = 0,45; 0,45/0,21 = 2,14 → 3 linhas de 0,15, em 1,925, 2,075 e 2,225;
- faixa de 0,16: I = 0,16 · 0,16³/12 = 5,4613e-5 m⁴; a de 0,15: I = 0,15 · 0,16³/12 = 5,12e-5 m⁴;
- ponta sobre a V3 (eixo x = 0, face x = 0,10): 0,10 com 0,01 a I/200 e 0,09 a I; flexibilidades em série sob momento
  constante (Ghali, Neville e Brown, *Structural Analysis*, 6.ª ed., cap. 6): I_eq/I = 0,10/(0,09 + 0,01·200) = 0,047847
  (com o critério em 20, o valor antigo: 0,10/(0,09 + 0,01·20) = 0,344828);
- vigota em 0,635: a T da S.5d3, I = 5,7273e-5 m⁴ (conta no test_grelha_trelicada_s5d3), embora a tributária seja
  (0,635 − 0,18)/2 + 0,21 = 0,4375.
"""
import dataclasses

import pytest

from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos
from tests.test_grelha_trelicada_s5a import _barra_x, _caso, _linhas

pytestmark = pytest.mark.usefixtures("faixa_larga_antes_d3136", "viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303", "plastifica_face_ao_eixo", "bordas_antes_da_s5d5")      # D-377: o toco sobre a viga, face ao eixo

FILEIRAS = [(0.26, 0.59), (0.68, 1.01), (1.10, 1.43), (1.52, 1.85)]
VIGOTAS = [0.635, 1.055, 1.475]
FAIXAS = {0.18: 0.16, 1.925: 0.15, 2.075: 0.15, 2.225: 0.15}


def _no_meio(s, y):
    """A barra de laje em x na linha y que passa por x = 1,5 (meio do vão)."""
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), (xb, _yb) = _pontos(s, b)
        if _direcao(s, b) == "x" and abs(ya - y) < 1e-6 and min(xa, xb) <= 1.5 <= max(xa, xb):
            return b
    raise AssertionError(f"sem barra em y = {y} no meio do vão")


def _com_blocos():
    proj, ed, cob, laje = _caso()
    n = laje.nervura
    forma = dataclasses.replace(n.forma, comprimento=1.20)
    vazios = [el.VazioLaje((x, round((a + b) / 2, 6))) for a, b in FILEIRAS for x in (0.70, 1.90)]
    laje.nervura = dataclasses.replace(n, forma=forma, vazios=vazios)
    return proj, ed, cob, laje


def test_linhas_das_vigotas_e_das_faixas_de_borda():
    proj, ed, cob, _laje = _com_blocos()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "x") == sorted(VIGOTAS + list(FAIXAS))
    assert _linhas(s, "y") == []


def test_secao_da_faixa_de_borda():
    proj, ed, cob, _laje = _com_blocos()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    for y, b in FAIXAS.items():
        barra = _no_meio(s, y)
        sec = secoes[barra.secao_id]
        assert sec.forma == "Retangular"
        assert sec.iy == pytest.approx(b * 0.16 ** 3 / 12, rel=1e-9)
        assert dict(barra.modificadores)["grelha"][3] == pytest.approx(1 / 100)
    assert 0.16 * 0.16 ** 3 / 12 == pytest.approx(5.4613e-5, rel=1e-4)


def test_ponta_da_faixa_sobre_a_viga_com_divisor_200():
    proj, ed, cob, _laje = _com_blocos()
    s = _gerar(proj, ed, cob)
    toco = _barra_x(s, 0.18, 0.0, 0.1)
    assert dict(toco.modificadores)["grelha"][1] == pytest.approx(0.10 / (0.09 + 0.01 * 200), rel=1e-9)
    assert 0.10 / 2.09 == pytest.approx(0.047847, rel=1e-4)
    vigota = _barra_x(s, 0.635, 0.0, 0.1)                 # a vigota com o mesmo divisor especial 200
    assert dict(vigota.modificadores)["grelha"][1] == pytest.approx(0.10 / (0.09 + 0.01 * 200), rel=1e-9)


def test_ponta_da_faixa_com_o_criterio_em_20():
    proj, ed, cob, _laje = _com_blocos()
    proj.criterios.append(Criterio("grelha_divisor_plastificacao_borda_trelicada", 20.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    toco = _barra_x(s, 0.18, 0.0, 0.1)
    assert dict(toco.modificadores)["grelha"][1] == pytest.approx(0.10 / (0.09 + 0.01 * 20), rel=1e-9)
    assert 0.10 / 0.29 == pytest.approx(0.344828, rel=1e-5)


def test_vigota_vizinha_com_a_t_do_intereixo():
    proj, ed, cob, _laje = _com_blocos()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    vigota = _no_meio(s, 0.635)
    assert vigota.largura_tributaria == pytest.approx(0.4375)
    assert secoes[vigota.secao_id].iy == pytest.approx(5.7273e-5, rel=1e-4)


def test_criterio_zero_volta_a_vigota_encostada():
    """`grelha_trelicada_faixa_borda` = 0: a regra da S.5 (vigota por fora de cada fileira da ponta, base 0,12:
    0,26 − 0,06 = 0,20 e 1,85 + 0,06 = 1,91), sem faixa de borda."""
    proj, ed, cob, _laje = _com_blocos()
    proj.criterios.append(Criterio("grelha_trelicada_faixa_borda", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "x") == [0.2, *VIGOTAS, 1.91]


def test_largura_da_faixa_pelo_criterio():
    """`grelha_trelicada_largura_faixa_borda` = 2 (2 intereixos = 0,84): cada borda numa linha só (0,18 e 2,075)."""
    proj, ed, cob, _laje = _com_blocos()
    proj.criterios.append(Criterio("grelha_trelicada_largura_faixa_borda", 2.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "x") == [0.18, *VIGOTAS, 2.075]


def test_furo_no_meio_das_fileiras_nao_tira_a_faixa():
    """Revisão da S.5d4: um furo de 0,25 × 0,03 em (1,20–1,45; 1,06–1,09) corta a perpendicular do meio das fileiras
    (x = 1,30) entre as fileiras; a face de cada lado é achada no trecho que contém a fileira da ponta e as faixas
    ficam as mesmas."""
    proj, ed, cob, laje = _com_blocos()
    laje.furos = [[(1.20, 1.06), (1.45, 1.06), (1.45, 1.09), (1.20, 1.09)]]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert set(FAIXAS) <= set(_linhas(s, "x"))


def test_trelicada_a_90_graus():
    """A mesma laje transposta (2,40 × 3,00, vigotas em y): as faixas e as vigotas nas mesmas coordenadas, em x."""
    proj, ed, cob, laje = _caso(angulo=90.0, lx=2.4, ly=3.0)
    n = laje.nervura
    vazios = [el.VazioLaje((round((a + b) / 2, 6), y)) for a, b in FILEIRAS for y in (0.70, 1.90)]
    laje.nervura = dataclasses.replace(n, forma=dataclasses.replace(n.forma, comprimento=1.20), vazios=vazios)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "y") == sorted(VIGOTAS + list(FAIXAS))
    assert _linhas(s, "x") == []
