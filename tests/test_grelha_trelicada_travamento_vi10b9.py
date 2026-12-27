"""VI.10b9 (achado C12 das obras reais, D-1280): nervuras de travamento da treliçada pelo desenho dos blocos, como o .GRE
do TQS V22 das 53 treliçadas das três obras: cada faixa sem bloco ao longo da vigota vira uma barra transversal na
linha do meio dela, retângulo b × (h − 0,03) (b = largura da faixa; 0,10 × 0,17 nas lajes H16+4: I = 4,094e-5 m⁴,
conferido no .GRE), torção ÷ 100 e, na ponta sobre a viga, um trecho de 0,01 m com a flexão ÷ 200 (o mesmo da vigota:
I_trecho/I_barra = 1/200 nos quatro pares de seções lidos); de viga a viga quando a faixa atravessa todas as colunas
de blocos, senão de vigota a vigota; a carga é q × b.

Caso: o do `test_grelha_bordas_s5d5` (laje 3,00 × 2,40, vigas 20 × 50, faces x = 0,10 e 2,90; fileiras de blocos em
y (0,26–0,59), (0,68–1,01), (1,10–1,43), (1,52–1,85); vigotas em x entre elas, em 0,635, 1,055 e 1,475; espessura
0,16). À mão:
- blocos de 1,10 com centros em x 0,70 e 1,90: 0,15–1,25 e 1,35–2,45 em todas as fileiras → faixa 1,25–1,35 em todas:
  linha y em x = 1,30, b = 0,10, h = 0,13, I = 0,10 · 0,13³/12 = 1,83083e-5 m⁴; sobras 0,05 (x = 0,125) e 0,45
  (x = 2,675) são as transversais de borda da S.5d5;
- blocos de 1,20 (0,10–1,30 e 1,30–2,50) sem o de x = 0,70 nas fileiras 2 e 3: faixa 0,10–1,30 só nelas → linha y em
  x = 0,70, b = 1,20, de vigota a vigota: y de 0,635 a 1,475; I = 1,20 · 0,13³/12 = 2,197e-4 m⁴.
"""
import dataclasses

import pytest

from estructo.lajes import trelicada as tl
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from tests.test_grelha_bordas_s5d5 import FILEIRAS, _barra_em, _trelicada
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos
from tests.test_grelha_trelicada_s5a import _linhas

pytestmark = pytest.mark.usefixtures("faixa_larga_antes_d3136", "viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior


def _com_faixa():
    proj, ed, cob, laje = _trelicada()
    n = laje.nervura
    laje.nervura = dataclasses.replace(n, forma=dataclasses.replace(n.forma, comprimento=1.10))
    return proj, ed, cob, laje


def _sem_bloco():
    proj, ed, cob, laje = _trelicada()
    n = laje.nervura
    vazios = [v for i, (a, b) in enumerate(FILEIRAS) for v in n.vazios
              if abs(v.centro[1] - round((a + b) / 2, 6)) < 1e-9 and not (i in (1, 2) and abs(v.centro[0] - 0.70) < 1e-9)]
    laje.nervura = dataclasses.replace(n, vazios=vazios)
    return proj, ed, cob, laje


def _trechos(s, x):
    return sorted((min(p[1] for p in _pontos(s, b)), max(p[1] for p in _pontos(s, b)))
                  for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "y" and abs(_pontos(s, b)[0][0] - x) < 1e-6)


def test_regra_pura_faixa_inteira_e_parcial():
    class C:
        def __init__(self, x0, x1, y0, y1):
            self.contorno = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    inteira = [C(x0, x1, a, b) for a, b in FILEIRAS for x0, x1 in ((0.15, 1.25), (1.35, 2.45))]
    assert tl.travamentos_dos_enchimentos(inteira, "x", (0.635, 1.055, 1.475)) == [(1.3, pytest.approx(0.10), None)]
    parcial = [C(x0, x1, a, b) for i, (a, b) in enumerate(FILEIRAS) for x0, x1 in ((0.10, 1.30), (1.30, 2.50))
               if not (i in (1, 2) and x0 == 0.10)]
    assert tl.travamentos_dos_enchimentos(parcial, "x", (0.635, 1.055, 1.475)) == [
        (0.7, pytest.approx(1.20), (0.635, 1.475))]
    assert tl.travamentos_dos_enchimentos(inteira, "x", folga_min=0.11) == []      # faixa menor que o mínimo


def test_travamento_de_faixa_inteira_de_viga_a_viga():
    proj, ed, cob, _laje = _com_faixa()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert 1.3 in _linhas(s, "y")
    secoes = {x.id: x for x in s.secoes}
    barra = _barra_em(s, "y", 1.3, 1.2)
    assert secoes[barra.secao_id].iy == pytest.approx(0.10 * 0.13 ** 3 / 12, rel=1e-9)
    assert 0.10 * 0.13 ** 3 / 12 == pytest.approx(1.83083e-5, rel=1e-5)
    assert 0.10 * 0.17 ** 3 / 12 == pytest.approx(4.094e-5, rel=1e-3)          # o I do .GRE da L106 (H16+4)
    assert dict(barra.modificadores)["grelha"][3] == pytest.approx(1 / 100)
    t = _trechos(s, 1.3)
    assert t[0][0] < 0.11 and t[-1][1] > 2.29                                   # de face a face (as vigas)


def test_ponta_do_travamento_com_a_flexao_dividida_por_200():
    proj, ed, cob, _laje = _com_faixa()
    proj.criterios.append(Criterio("grelha_comprimento_plastificado", 1.0, "edifício", ed.id))   # toco face ao eixo
    s = _gerar(proj, ed, cob)
    toco = _barra_em(s, "y", 1.3, 0.05)
    # 0,10 da face ao eixo, 0,01 com I/200 (Ghali, Neville e Brown, Structural Analysis, 6.ª ed., cap. 6, em série)
    assert dict(toco.modificadores)["grelha"][1] == pytest.approx(0.10 / (0.09 + 0.01 * 200), rel=1e-9)


def test_travamento_parcial_de_vigota_a_vigota():
    proj, ed, cob, _laje = _sem_bloco()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert 0.7 in _linhas(s, "y")
    t = _trechos(s, 0.7)
    assert t[0][0] == pytest.approx(0.635) and t[-1][1] == pytest.approx(1.475)
    secoes = {x.id: x for x in s.secoes}
    assert secoes[_barra_em(s, "y", 0.7, 1.0).secao_id].iy == pytest.approx(1.20 * 0.13 ** 3 / 12, rel=1e-9)
    nos_vigota = {round(p[0], 6) for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "x"
                  and abs(_pontos(s, b)[0][1] - 1.055) < 1e-6 for p in _pontos(s, b)}
    assert 0.7 in nos_vigota                                                    # nó rígido na vigota cruzada


def test_travamento_desligado_pelo_criterio():
    proj, ed, cob, _laje = _com_faixa()
    proj.criterios.append(Criterio("grelha_trelicada_travamentos", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert 1.3 not in _linhas(s, "y")
