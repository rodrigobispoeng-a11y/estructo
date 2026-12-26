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
    proj.criterios.append(Criterio("grelha_trelicada_macico_cortes_dos_blocos", 0.0, "edifício", ed.id))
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


def test_d2949_as_pontas_dos_blocos_das_outras_colunas_dividem_o_buraco():
    """OBRA-10 limpa, Cobertura, L305 (FOR0007M.GRE, TQS V26), junto do P305: coluna de x 23,327 a 23,727 com o buraco de y
    21,3093 a 22,3093; pontas de blocos recortados de outras colunas em 21,4832, 22,0856 e 22,1443. Lido no TQS: transversais
    em 21,396 (0,1739), 21,784 (0,6024), 22,115 (0,0587) e 22,227 (0,1650), de x 23,152 a 23,772; longitudinais 0,1333 em
    23,394, 23,527 e 23,660, de 21,396 a 22,227. A face do pilar (22,0043) não corta."""
    def coluna(x0, *trechos):
        return [C(x0, x0 + 0.40, a, b) for a, b in trechos]
    corrida = ((20.7143, 21.3093), (21.3093, 22.3093), (22.3093, 23.3093))
    blocos = [*coluna(17.677, (22.1443, 22.3093), corrida[2]), *coluna(18.167, (22.0856, 22.3093), corrida[2]),
              *coluna(22.577, *corrida), *coluna(23.327, corrida[0], corrida[2]), *coluna(23.817, *corrida),
              *coluna(37.567, corrida[0], (21.4832, 22.3093), corrida[2])]
    vigotas = (18.122, 22.532, 23.035, 23.152, 23.269, 23.772, 24.262)
    pilar = [(23.157, 22.0043), (23.457, 22.0043), (23.457, 22.1443), (23.157, 22.1443)]
    m = tl.macicos_dos_enchimentos(blocos, "y", vigotas, 0.13, [pilar], cortes_dos_blocos=True)
    assert len(m) == 1
    assert [t[0] for t in m[0]["transversais"]] == pytest.approx([21.396, 21.784, 22.115, 22.227], abs=1e-3)
    assert [t[1] for t in m[0]["transversais"]] == pytest.approx([0.1739, 0.6024, 0.0587, 0.1650], abs=1e-4)
    assert all(t[2] == (23.152, 23.772) for t in m[0]["transversais"])
    assert m[0]["longitudinais"] == pytest.approx([23.394, 23.527, 23.660], abs=1e-3)
    assert m[0]["limite"] == pytest.approx((21.396, 22.227), abs=1e-3)


def test_d2949_sem_ponta_de_bloco_dentro_do_buraco_e_so_travamento():
    """L302 da mesma planta: buraco de 1,00 sem ponta de bloco dentro → uma barra de 1,00 × 0,17 no meio (y = 32,551), sem
    longitudinais, mesmo com o P302 dentro. Na grelha do caso de cima: o travamento de 0,60 × 0,13 em x = 1,0."""
    assert tl.macicos_dos_enchimentos(_blocos(), "x", (0.635, 1.055, 1.475), 0.13, cortes_dos_blocos=True) == []
    proj, ed, cob, _laje = _laje_com_buraco()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    assert secoes[_barra_em(s, "y", 1.0, 0.845).secao_id].iy == pytest.approx(0.60 * 0.13 ** 3 / 12, rel=1e-9)
    assert not any(_direcao(s, b) == "x" and abs(_pontos(s, b)[0][1] - 0.7625) < 1e-6 for b in _de_tipo(s, "grelha_laje"))


def test_d2949_o_travamento_termina_na_vigota_do_meio_das_justapostas():
    """L302: blocos de x 28,717–29,117, 29,207–29,607 e 29,957–30,357; vigotas 29,162 e, no vão de 0,35, 29,665, 29,782 e
    29,899. Lido no TQS: a barra de 1,00 (y = 32,551) vai de 29,162 a 29,782, a do meio, e não a 29,665, a encostada."""
    corrida = ((31.0511, 32.0511), (32.0511, 33.0511), (33.0511, 34.0511))
    blocos = [C(x, x + 0.40, a, b) for x in (28.717, 29.207, 29.957) for a, b in corrida if (x, a) != (29.207, 32.0511)]
    vigotas = (29.162, 29.665, 29.782, 29.899)
    for degraus in (False, True):
        for meio, fim in ((True, 29.782), (False, 29.665)):
            c, b, lim = tl.travamentos_dos_enchimentos(blocos, "y", vigotas, degraus=degraus, ate_o_meio=meio)[0]
            assert (c, b) == pytest.approx((32.5511, 1.0)) and lim == (29.162, fim)
