"""VI.3d (D-1413): bloco que falta no meio de uma coluna de blocos da treliçada = região maciça, como o FOR0007M.GRE do
TQS V26 da OBRA-10 (Cobertura, L305 junto dos P305–P307): ao longo da vigota, n = arredondado(vão / 0,13) barras
retangulares vão / n × h (seção 25: 3 × 0,1333 × 0,16 no vão de 0,40); na transversal, uma barra no meio de cada faixa
do buraco, com faixas de 4/3 · 0,13 nas pontas (seção 33: 0,1739) e as faces do pilar dividindo as faixas.

Caso (o da `test_grelha_bordas_s5d5`, blocos de 0,60 em x: 0,10–0,70, 0,70–1,30, 1,30–1,90, 1,90–2,50 em cada
fileira; vigotas em x a 0,635, 1,055 e 1,475), sem o bloco de x 0,70–1,30 da fileira 2 (y 0,68–1,01). À mão:
- vão da coluna w = 1,01 − 0,68 = 0,33; n = round(0,33 / 0,13) = round(2,54) = 3; b = 0,11; linhas em y = 0,68 +
  (i + 0,5) · 0,11 = 0,735, 0,845, 0,955; I = 0,11 · 0,16³ / 12 = 3,7547e-5 m⁴;
- buraco em x de 0,70 a 1,30 (0,60); d = 4/3 · 0,13 = 0,17333; 0,60 > 1,5 d: corte em 0,87333; o resto, 0,42667 > 1,5 d:
  corte em 1,12667 → transversais em x = 0,78667 (b = 0,17333), 1,0 (b = 0,25333) e 1,21333 (b = 0,17333), h = 0,16 −
  0,03 = 0,13, de vigota a vigota (0,635 a 1,055);
- as longitudinais vão da primeira à última transversal: x de 0,78667 a 1,21333.
"""
import dataclasses

import pytest

from estructo.lajes import trelicada as tl
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_bordas_s5d5 import FILEIRAS, _barra_em, _caso
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos

D = 4.0 / 3.0 * 0.13


class C:
    def __init__(self, x0, x1, y0, y1):
        self.contorno = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _blocos(sem=((1, 0.70),)):
    return [C(x0, x0 + 0.60, a, b) for i, (a, b) in enumerate(FILEIRAS) for x0 in (0.10, 0.70, 1.30, 1.90)
            if (i, x0) not in sem]


def _laje_com_buraco():
    proj, ed, cob, laje = _caso()
    n = laje.nervura
    forma = dataclasses.replace(n.forma, comprimento=0.60)
    vazios = [el.VazioLaje((x, round((a + b) / 2, 6))) for i, (a, b) in enumerate(FILEIRAS)
              for x in (0.40, 1.00, 1.60, 2.20) if not (i == 1 and x == 1.00)]
    laje.nervura = dataclasses.replace(n, forma=forma, vazios=vazios)
    return proj, ed, cob, laje


def test_regra_pura_buraco_no_meio_da_coluna():
    m = tl.macicos_dos_enchimentos(_blocos(), "x", (0.635, 1.055, 1.475), 0.13)
    assert len(m) == 1
    m = m[0]
    # buraco de 33 cm: o TQS V26 divide o maciço de 33 em 2 (EST-OP-LAJES-JUSS, D-2632), não em 3 (hipótese da D-1413)
    assert m["longitudinais"] == pytest.approx([0.7625, 0.9275])
    assert m["b"] == pytest.approx(0.165)
    assert [t[0] for t in m["transversais"]] == pytest.approx([0.70 + D / 2, 1.0, 1.30 - D / 2])
    assert [t[1] for t in m["transversais"]] == pytest.approx([D, 0.60 - 2 * D, D])
    assert all(t[2] == pytest.approx((0.635, 1.055)) for t in m["transversais"])
    assert m["limite"] == pytest.approx((0.70 + D / 2, 1.30 - D / 2))


def test_regra_pura_faixa_que_atravessa_as_colunas_e_travamento():
    # sem o bloco do meio nas fileiras 2 e 3: as colunas vizinhas não cobrem o buraco → só o travamento (D-1280)
    assert tl.macicos_dos_enchimentos(_blocos(((1, 0.70), (2, 0.70))), "x", (0.635, 1.055, 1.475), 0.13) == []
    # buraco na coluna da ponta: fica a regra antiga
    assert tl.macicos_dos_enchimentos(_blocos(((0, 0.70),)), "x", (0.635, 1.055, 1.475), 0.13) == []


def test_regra_pura_pilar_no_buraco_divide_as_faixas():
    pilar = [(1.10, 0.75), (1.20, 0.75), (1.20, 1.20), (1.10, 1.20)]      # faces em x 1,10 e 1,20; passa de y 1,01
    m = tl.macicos_dos_enchimentos(_blocos(), "x", (0.635, 1.055, 1.475), 0.13, [pilar])[0]
    cortes = [0.70, 0.70 + D, 1.10, 1.20, 1.30]                           # a última faixa (0,10) não se divide
    assert [t[0] for t in m["transversais"]] == pytest.approx([(a + b) / 2 for a, b in zip(cortes, cortes[1:])])
    assert all(t[2] == pytest.approx((0.635, 1.475)) for t in m["transversais"])   # até a vigota depois do pilar


def test_grelha_com_o_macico_do_buraco():
    proj, ed, cob, _laje = _laje_com_buraco()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    secoes = {x.id: x for x in s.secoes}
    for y in (0.7625, 0.9275):
        b = _barra_em(s, "x", y, 1.0)
        assert secoes[b.secao_id].iy == pytest.approx(0.165 * 0.16 ** 3 / 12, rel=1e-9)
        xs = [p[0] for bb in _de_tipo(s, "grelha_laje") if _direcao(s, bb) == "x"
              and abs(_pontos(s, bb)[0][1] - y) < 1e-6 for p in _pontos(s, bb)]
        assert min(xs) == pytest.approx(0.70 + D / 2) and max(xs) == pytest.approx(1.30 - D / 2)
    assert 0.165 * 0.16 ** 3 / 12 == pytest.approx(5.632e-5, rel=1e-4)
    t = _barra_em(s, "y", 1.0, 0.845)
    assert secoes[t.secao_id].iy == pytest.approx((0.60 - 2 * D) * 0.13 ** 3 / 12, rel=1e-9)


def test_criterio_desligado_volta_ao_travamento():
    proj, ed, cob, _laje = _laje_com_buraco()
    proj.criterios.append(Criterio("grelha_trelicada_macico_do_buraco", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert not any(_direcao(s, b) == "x" and abs(_pontos(s, b)[0][1] - 0.845) < 1e-6 for b in _de_tipo(s, "grelha_laje"))
    secoes = {x.id: x for x in s.secoes}
    t = _barra_em(s, "y", 1.0, 0.845)                                     # D-1280: uma faixa de 0,60 no meio
    assert secoes[t.secao_id].iy == pytest.approx(0.60 * 0.13 ** 3 / 12, rel=1e-9)
