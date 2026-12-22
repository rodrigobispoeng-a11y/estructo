"""D-1395 (08/12/2026, TR.6b): vigotas justapostas como o TQS.

- contagem: o vão entre os blocos dividido pela largura da base da vigota de fábrica (13 cm, PARFOR.DAT do TQS
  «Largura da vigota trelicada»), arredondado: 35 cm → 3 justapostas a 11,67 cm (.GRE da OBRA-3 e da OBRA-10). Com a base
  de 9 cm (intereixo − bloco) saíam 4;
- seção na grelha: T de alma 11,67 cm na altura toda e mesa de 25 cm com a capa de 4 cm (as mesmas medidas no .GRE do
  TQS V26 em todas as justapostas das obras reais), não a T da vigota corrente escalada pela largura tributária.
Oráculo: cálculo à mão no próprio teste (teorema dos eixos paralelos) e a inércia do .GRE do TQS (OBRA-3 03-COBERTURA,
seção 23: I = 1,063E-4 m⁴).
"""
from __future__ import annotations

import pytest

from estructo.analitico import grelha as gr
from estructo.lajes import trelicada as tl


class _Cubeta:
    def __init__(self, y0, y1):
        self.contorno = [(0.0, y0), (5.0, y0), (5.0, y1), (0.0, y1)]


def test_tres_justapostas_num_vao_de_35_cm():
    # blocos de 40 com nervura de 9 entre eles, e um vão de 35 cm (OBRA-3 L304: 4,476 a 4,826)
    cub = [_Cubeta(3.586, 3.986), _Cubeta(4.076, 4.476), _Cubeta(4.826, 5.226), _Cubeta(5.316, 5.716)]
    faces = (3.0, 6.3)
    antes = tl.vigotas_dos_enchimentos(cub, "x", faces, 0.09)
    agora = tl.vigotas_dos_enchimentos(cub, "x", faces, 0.09, 0.13)
    entre = [c for c in agora if 4.476 < c < 4.826]
    assert len([c for c in antes if 4.476 < c < 4.826]) == 4          # 0,35 / 0,09 = 3,9 → 4
    assert len(entre) == 3                                              # 0,35 / 0,13 = 2,7 → 3, como o TQS
    assert entre == pytest.approx([4.476 + (i + 0.5) * 0.35 / 3 for i in range(3)], abs=1e-4)
    # nervura corrente de 9 cm: uma vigota só (0,09 / 0,13 = 0,7 → 1)
    assert [c for c in agora if 3.986 < c < 4.076] == pytest.approx([4.031])


def test_secao_da_justaposta_igual_ao_gre_do_tqs():
    g = object.__new__(gr._Gerador)
    g.secoes = {}
    g._nerv = {"capa": 0.04}
    s = g.secoes[g.secao_justaposta(0.35 / 3, 0.20)]
    # à mão: alma 0,1167 × 0,16 (centro a 0,08) e mesa 0,25 × 0,04 (centro a 0,18)
    bw, a1, a2 = 0.35 / 3, 0.35 / 3 * 0.16, 0.25 * 0.04
    y = (a1 * 0.08 + a2 * 0.18) / (a1 + a2)
    i = bw * 0.16 ** 3 / 12 + a1 * (0.08 - y) ** 2 + 0.25 * 0.04 ** 3 / 12 + a2 * (0.18 - y) ** 2
    assert s.area == pytest.approx(a1 + a2)
    assert s.iy == pytest.approx(i)
    assert s.iy == pytest.approx(1.063e-4, rel=2e-3)                  # .GRE do TQS, seção 23 da OBRA-3


def test_linha_justaposta_e_corrente():
    g = object.__new__(gr._Gerador)
    g._nerv = {"posicoes": {"x": [4.031, 4.534, 4.651, 4.767, 5.271]}, "intereixo": {"x": 0.49}}
    assert g.justaposta("x", 4.031) is None                             # vizinha a 50 cm: corrente
    assert g.justaposta("x", 4.651) == pytest.approx(0.116)
    assert g.justaposta("x", 4.534) == pytest.approx(0.117)
    assert g.justaposta("x", 4.4) is None                               # fora das linhas
