"""D-3136 (VI.11f4j, 25/12/2026): transversais da faixa maciça larga de borda da treliçada, como o TQS.

Oráculo: coordenadas e larguras das barras nos .GRE do TQS (só no material privado):
- OBRA-12, Cobertura, L202: blocos até y = 22,480; vigotas da faixa em 22,545 (13 cm), 22,675, 22,805...; as transversais de 0,425 × 2 e
  1,00 × 4 começam em 22,675 e vão à viga; o travamento de 0,10 em x = 4,323 é o que já existia.
- OBRA-9, Superior, L205: blocos até y = 4,482; vigotas em 4,565 (16,5 cm), 4,707...; as transversais começam em 4,565.
"""
import math
from types import SimpleNamespace

import pytest

from estructo.lajes.trelicada import transversais_da_faixa_larga


def _blocos(xs, y0, y1, gira=False):
    def poli(a, b):
        q = [(a, y0), (b, y0), (b, y1), (a, y1)]
        return SimpleNamespace(contorno=[(y, x) for x, y in q] if gira else q)
    return [poli(a, b) for a, b in xs]


L202 = [(1.848, 2.273), (2.273, 3.273), (3.273, 4.273), (4.373, 5.373), (5.373, 6.373), (6.373, 6.798)]
L205 = [(24.406, 24.906), (24.906, 25.906), (26.006, 27.006), (27.006, 27.506)]
VIGOTAS_202 = [22.545, 22.675, 22.805, 22.93]
VIGOTAS_205 = [4.565, 4.707, 4.827]


@pytest.mark.parametrize("gira", [False, True])
def test_l202_da_obra_12(gira):
    saida = transversais_da_faixa_larga(_blocos(L202, 22.08, 22.48, gira), "y" if gira else "x", [(1, VIGOTAS_202)], 0.13,
                                        [(4.323, 0.10, None)])
    assert [c for c, _b, _l in saida] == pytest.approx([2.060, 2.773, 3.773, 4.873, 5.873, 6.585], abs=1e-3)
    assert [b for _c, b, _l in saida] == pytest.approx([0.425, 1.0, 1.0, 1.0, 1.0, 0.425])
    assert {lim for _c, _b, lim in saida} == {(22.675, math.inf)}


def test_l205_da_obra_9():
    saida = transversais_da_faixa_larga(_blocos(L205, 4.082, 4.482), "x", [(1, VIGOTAS_205)], 0.13, [(25.956, 0.10, None)])
    assert [(round(c, 3), round(b, 3)) for c, b, _l in saida] == [(24.656, 0.5), (25.406, 1.0), (26.506, 1.0), (27.256, 0.5)]
    assert {lim for _c, _b, lim in saida} == {(4.565, math.inf)}


def test_faixa_antes_dos_blocos_e_a_imagem_no_espelho():
    espelho = _blocos(L202, -22.48, -22.08)
    saida = transversais_da_faixa_larga(espelho, "x", [(0, [-v for v in VIGOTAS_202])], 0.13, [(4.323, 0.10, None)])
    assert len(saida) == 6 and {lim for _c, _b, lim in saida} == {(-math.inf, -22.675)}


def test_travamento_que_nao_chega_a_viga_nao_ocupa_o_trecho():
    blocos = _blocos(L202, 22.08, 22.48)
    curto = [(4.323, 0.10, (20.0, 22.035))]
    ate_a_viga = [(4.323, 0.10, (20.0, math.inf))]
    centros = [[round(c, 3) for c, *_ in transversais_da_faixa_larga(blocos, "x", [(1, VIGOTAS_202)], 0.13, t)] for t in (curto, ate_a_viga)]
    assert 4.323 in centros[0] and 4.323 not in centros[1]


def test_na_grelha_cada_trecho_da_mesma_linha_tem_a_sua_largura():
    """Laje do `test_grelha_trelicada_macico_vi3d` (blocos de 0,60 em x, sem o de 0,70 a 1,30 da fileira 2; faixa de borda de y = 1,85 à
    face em 2,30, 0,45 > intereixo de 0,42). À mão, na linha x = 1,0: no buraco, entre as vigotas de y 0,635 e 1,055, a transversal
    tem 0,60 − 2 · 4/3 · 0,13 = 0,2533; na faixa larga, o trecho entre pontas de bloco, 0,60. A faixa de 0,45 tem 3 vigotas de 0,15 (1,925,
    2,075 e 2,225); a primeira está a 7,5 cm do bloco, mais de meia vigota (6,5 cm), e a transversal começa nela."""
    from estructo.modelo import Criterio
    from tests.test_grelha_bordas_s5d5 import _barra_em
    from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos
    from tests.test_grelha_trelicada_macico_vi3d import _laje_com_buraco
    proj, ed, cob, _laje = _laje_com_buraco()
    proj.criterios.append(Criterio("grelha_trelicada_macico_cortes_dos_blocos", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    secoes = {x.id: x for x in s.secoes}
    inercia = [secoes[_barra_em(s, "y", 1.0, y).secao_id].iy for y in (0.845, 2.0)]
    assert inercia == pytest.approx([(0.60 - 8 / 3 * 0.13) * 0.13 ** 3 / 12, 0.60 * 0.13 ** 3 / 12], rel=1e-9)
    ys = [p[1] for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "y" and abs(_pontos(s, b)[0][0] - 1.0) < 1e-6 for p in _pontos(s, b)]
    assert not any(1.055 + 1e-6 < y < 1.925 - 1e-6 for y in ys) and max(ys) > 2.29
