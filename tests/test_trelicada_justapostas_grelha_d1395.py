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
    g._nerv = {"capa": 0.04, "bloco": 0.40}
    s = g.secoes[g.secao_justaposta(0.35 / 3, 3, 0.20)]
    # à mão: alma 0,1167 × 0,16 (centro a 0,08) e mesa 0,25 × 0,04 (centro a 0,18)
    bw, a1, a2 = 0.35 / 3, 0.35 / 3 * 0.16, 0.25 * 0.04
    y = (a1 * 0.08 + a2 * 0.18) / (a1 + a2)
    i = bw * 0.16 ** 3 / 12 + a1 * (0.08 - y) ** 2 + 0.25 * 0.04 ** 3 / 12 + a2 * (0.18 - y) ** 2
    assert s.area == pytest.approx(a1 + a2)
    assert s.iy == pytest.approx(i)
    assert s.iy == pytest.approx(1.063e-4, rel=2e-3)                  # .GRE do TQS, seção 23 da OBRA-3


def _gerador(vaos, intereixo=0.49, bloco=0.40):
    g = object.__new__(gr._Gerador)
    g.secoes = {}
    g._nerv = {"capa": 0.04, "bloco": bloco, "intereixo": {"x": intereixo}, "vaos": {"x": vaos}, "largura_vigota": 0.13}
    return g


def test_linha_justaposta_e_corrente():
    g = _gerador([(3.986, 4.076), (4.476, 4.826), (5.226, 5.316)])
    assert g.justaposta("x", 4.031) is None                             # nervura de 9 cm: corrente
    for c in (4.534, 4.651, 4.767):
        assert g.justaposta("x", c) == (pytest.approx(0.35 / 3), 3)
    assert g.justaposta("x", 4.4) is None                               # no bloco


# D-2632: vão maciço (cm) entre blocos de 33 (intereixo 42, h 16, capa 4) e as seções do FOR*M.GRE do TQS V26 nele
# (EST-OP-LAJES-JUSS e JUS2): quantidade, alma e mesa em cm (0 = retângulo)
SONDA = [(12, 1, 12.0, 0), (15, 1, 15.0, 0), (18, 1, 18.0, 0), (19, 1, 19.0, 0), (20, 1, 20.0, 0), (22, 2, 11.0, 27.5),
         (24, 2, 12.0, 0), (25, 2, 12.5, 0), (26, 2, 13.0, 0), (28, 2, 14.0, 0), (30, 2, 15.0, 0), (32, 2, 16.0, 0),
         (33, 2, 16.5, 0), (34, 2, 17.0, 0), (35, 3, 11.67, 22.67), (36, 3, 12.0, 0), (38, 3, 12.67, 0), (39, 3, 13.0, 0),
         (40, 3, 13.33, 0), (42, 3, 14.0, 0), (45, 3, 15.0, 0), (46, 3, 15.33, 0), (52, 4, 13.0, 0), (55, 4, 13.75, 0)]


@pytest.mark.parametrize("vao,n,bw,mesa", SONDA)
def test_secoes_dos_vaos_da_sonda_do_tqs(vao, n, bw, mesa):
    cub = [_Cubeta(1.0, 1.33), _Cubeta(1.33 + vao / 100, 1.66 + vao / 100)]
    entre = [c for c in tl.vigotas_dos_enchimentos(cub, "x", (0.0, 9.0), 0.09, 0.13) if 1.33 < c < 1.33 + vao / 100]
    assert len(entre) == n
    g = _gerador(tl.vaos_entre_fileiras(cub, "x"), 0.42, 0.33)
    for c in entre:
        d = dict(g.secoes[g.secao_justaposta(*g.justaposta("x", c), 0.16)].dimensoes)
        assert 100 * d["bw"] == pytest.approx(bw, abs=0.01)
        assert 100 * d["mesa"] == pytest.approx(mesa or bw, abs=0.01)


def test_retangulo_da_justaposta_a_mao():
    g = _gerador([], 0.42, 0.33)
    s = g.secoes[g.secao_justaposta(0.13, 2, 0.16)]
    assert s.area == pytest.approx(0.13 * 0.16) and s.iy == pytest.approx(0.13 * 0.16 ** 3 / 12)
    assert s.iz == pytest.approx(0.16 * 0.13 ** 3 / 12)


def test_d2948_vao_mais_estreito_que_a_nervura():
    """OBRA-10 limpa, Superior, L205 (FOR0006M.GRE, TQS V26): blocos de 0,40 com nervura de 0,09 e um vão de 0,06 entre dois
    blocos. A vigota desse vão é o retângulo 0,06 × 0,16, sem mesa; as vizinhas ficam com a T corrente (mesa de 0,475, a
    metade do vão de 0,06 mais o bloco e a metade do de 0,09). À mão: I = 0,06 · 0,16³ / 12 = 2,048e-5 m⁴."""
    g = _gerador([(3.986, 4.076), (4.476, 4.536), (4.936, 5.026)])
    assert g.justaposta("x", 4.031) is None and g.justaposta("x", 4.981) is None
    assert g.justaposta("x", 4.506) == (pytest.approx(0.06), 1)
    s = g.secoes[g.secao_justaposta(0.06, 1, 0.16)]
    assert s.area == pytest.approx(0.06 * 0.16) and s.iy == pytest.approx(2.048e-5)
    assert g.justaposta("x", 4.031) is None
    # a folga de meio centímetro do desenho (nervura de 0,086 no lugar de 0,09) não muda a corrente
    assert _gerador([(4.476, 4.562)]).justaposta("x", 4.519) is None
