"""Tabela de ferros e resumo no modelo do escritório (`tabela_aco`, pedido do Eng. Rodrigo de 14/11/2026).

Oráculo: as medidas do DXF de referência (em cm de papel no DXF, aqui em mm), conferidas à mão:
- colunas da tabela em 0 / 11,5 / 29,5 / 43,3 / 61,4 / 75,2 / 91,3 / 110 mm; cabeçalho de 13,12 mm com a linha sob
  COMPRIMENTO a 4,38 mm; faixa do elemento de 4,38 mm; posição de 3,5 mm.
- um elemento «P1» com 2 posições: altura 13,12 + 4,38 + 2 × 3,5 = 24,5 mm; a linha embaixo do título vai de 11,5 a
  110; não há linha horizontal entre as duas posições.
- QUANT 29 no campo de 5 caracteres que começa em 63,2 mm: o fim do campo é 63,2 + 5 × 0,78 × 2,0 = 71,0 mm; o texto
  «29» (2 caracteres, 3,12 mm) começa em 67,88 e tem o meio da base em 69,44 mm, 2,75 mm abaixo do topo da linha.
- resumo com ø5 (60A) e ø10 (50A): 4,38 + 8,75 + 2 × 3,5 + 2 × 4,38 = 28,89 mm; ø5 antes de ø10 (bitola crescente)
  e os totais na mesma ordem dos aços (60A, 50A).
"""
from __future__ import annotations

import pytest

from estructo.desenho import ferros as fe
from estructo.desenho import tabela_aco as ta


def _linhas():
    return [fe.LinhaTabela("P1", "50A", 1, "10", 4, 250, 1000), fe.LinhaTabela("P1", "60A", 2, "5", 29, 121, 3509)]


def _horizontais(d):
    return sorted({(round(l.pontos[0][1], 6), round(min(l.pontos[0][0], l.pontos[1][0]), 6),
                    round(max(l.pontos[0][0], l.pontos[1][0]), 6)) for l in d.linhas
                   if abs(l.pontos[0][1] - l.pontos[1][1]) < 1e-9}, reverse=True)


def test_grade_da_tabela_como_o_modelo():
    d = ta.desenho_tabela([("P1", _linhas())], (0.0, 0.0), 1000.0)
    assert _horizontais(d) == [(0.0, 0.0, 110.0), (-4.38, 75.2, 110.0), (-13.12, 0.0, 110.0), (-17.5, 11.5, 110.0),
                               (-24.5, 0.0, 110.0)]
    xs = sorted({round(l.pontos[0][0], 6) for l in d.linhas if abs(l.pontos[0][0] - l.pontos[1][0]) < 1e-9})
    assert xs == [0.0, 11.5, 29.5, 43.3, 61.4, 75.2, 91.3, 110.0]


def test_textos_centralizados_na_coluna():
    # pedido do Eng. Rodrigo (21/11/2026): valores, cabeçalho e títulos no meio da coluna (o desenho guarda o meio)
    d = ta.desenho_tabela([("P1", _linhas())], (0.0, 0.0), 1000.0)
    t = [x for x in d.textos if x.texto == "29"][0]
    assert t.pontos[0] == pytest.approx(((61.4 + 75.2) / 2, -(17.5 + 3.5 + 2.75)))
    quant = [x for x in d.textos if x.texto == "QUANT"][0]
    assert quant.pontos[0][0] == pytest.approx((61.4 + 75.2) / 2)
    assert t.altura_texto == 2.0 and t.fonte == "Romans"
    titulo = [x for x in d.textos if x.texto == "P1"][0]
    assert titulo.altura_texto == 2.5 and titulo.pontos[0][1] == pytest.approx(-(13.12 + 3.44))
    # o nome do elemento começa a 0,96 mm da borda esquerda (21/11/2026): meio = 0,96 + largura real / 2
    from estructo.desenho.fonte_romans import largura_do_texto
    assert titulo.pontos[0][0] == pytest.approx(0.96 + largura_do_texto("P1", 2.5) / 2)


def test_escala_e_origem():
    d = ta.desenho_tabela([("P1", _linhas())], (2.0, 3.0), 50.0)        # 1:50, mm × 0,05 m
    ys = [p[1] for l in d.linhas for p in l.pontos]
    xs = [p[0] for l in d.linhas for p in l.pontos]
    assert (min(xs), max(xs), max(ys), min(ys)) == pytest.approx((2.0, 2.0 + 5.5, 3.0, 3.0 - 24.5 * 0.05))


def test_resumo_ordem_e_altura():
    r = fe.resumo_aco([fe.Posicao("P1", 1, "50A", 10.0, 4, 250), fe.Posicao("P1", 2, "60A", 5.0, 29, 121)], 0.0)
    d = ta.desenho_resumo(r, (0.0, 0.0), 1000.0)
    ys = [p[1] for l in d.linhas for p in l.pontos]
    assert min(ys) == pytest.approx(-28.89)
    textos = [t.texto for t in d.textos]
    # ø5: 35,09 m × 0,1541 = 5,41 kgf → 5; ø10: 10 m × 0,6165 = 6,17 → 6
    assert textos[8:] == ["60A", "5", "35", "5", "50A", "10", "10", "6", "Peso Total        60A =", "5 kgf",
                          "Peso Total        50A =", "6 kgf"]


def test_tabela_e_resumo_juntos_com_10_mm_entre_eles():
    r = fe.resumo_aco([fe.Posicao("P1", 1, "50A", 10.0, 4, 250)], 0.0)
    d = ta.desenho([("P1", _linhas()[:1])], r, (0.0, 0.0), 1000.0)
    tops = sorted({round(l.pontos[0][1], 6) for l in d.linhas if abs(l.pontos[0][1] - l.pontos[1][1]) < 1e-9},
                  reverse=True)
    assert -21.0 in tops and -31.0 in tops and not any(-31.0 < y < -21.0 for y in tops)   # 13,12 + 4,38 + 3,5 = 21
    so_resumo = ta.desenho([], r, (0.0, 0.0), 1000.0)
    assert so_resumo.textos[0].texto == "RESUMO DE AÇO"
    assert so_resumo.textos[0].pontos[0][0] == pytest.approx(55.0)          # centralizado na largura (21/11)


def test_textos_acompanham_a_escala():
    # na escala 1:50 tudo (grade e textos) é o desenho em mm de papel × 0,05 m/mm; o texto não pode ficar fora da grade
    mm = ta.desenho_tabela([("P1", _linhas())], (0.0, 0.0), 1000.0)
    m = ta.desenho_tabela([("P1", _linhas())], (0.0, 0.0), 50.0)
    for a, b in zip(mm.textos, m.textos):
        assert b.pontos[0] == pytest.approx((a.pontos[0][0] * 0.05, a.pontos[0][1] * 0.05))
    r = fe.resumo_aco([fe.Posicao("P1", 1, "50A", 10.0, 4, 250)], 0.0)
    assert max(t.pontos[0][0] for t in ta.desenho_resumo(r, (0.0, 0.0), 50.0).textos) < 110.0 * 0.05
