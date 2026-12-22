"""TR.5d (D-1455): a vigota da borda de um retângulo da treliçada recortada tem a vizinha no retângulo ao lado.

OBRA-9 Superior L210 (pacote da emissão, 10/12/2026): a laje é recortada junto do P22 em dois retângulos; a justaposta
em −0,0776 (1.º retângulo, 32,43–37,39 m) tem a vizinha a 11,67 cm, em 0,0391 (2.º retângulo, 32,63–37,39 m). Cada
retângulo calculava as larguras só com as próprias vigotas (D-1391), e a justaposta da borda levava meio intereixo
(24,5 cm) do lado do outro retângulo: 0,303 m em vez de 0,117 m, V = 67,5 kN/m × 0,303 = 20,5 kN > VRd1 (a barra da
grelha dela, de 11,67 cm, tem 7,9 kN). O .GRE do TQS (Superior, FOR0004M) tem as três justapostas com alma de
0,1167 m (seção 26), a mesma largura da barra da grelha.

Oráculos: a largura à mão pela regra da D-1391 (metade da distância a cada vizinha, no máximo o intereixo) e a
sobreposição dos trechos ao longo do vão contada à mão.
"""
from __future__ import annotations

import pytest

from estructo.lajes import processamento as lpr
from estructo.lajes import trelicada as tl

I = 0.49                                       # intereixo da vigota das obras reais (m)
COORDS_1 = [-0.6976, -0.1943, -0.0776]          # 1.º retângulo da L210 (as três últimas)
COORDS_2 = [0.0391, 0.5424, 1.0324]             # 2.º retângulo (as três primeiras)
TRECHOS = {**{c: [(32.426, 37.386, 10, 10)] for c in COORDS_1},
           **{c: [(32.626, 37.386, 10, 10)] for c in COORDS_2}}


def test_largura_conta_a_vizinha_do_outro_retangulo():
    sem = tl.larguras_das_vigotas(COORDS_1, I)
    com = tl.larguras_das_vigotas(COORDS_1, I, vizinhas=[0.0391])
    # antes: do lado de cima, meio intereixo: (0,1167 + 0,49) / 2 = 0,3034
    assert sem[-0.0776] == pytest.approx((0.1167 + 0.49) / 2)
    # com a vizinha do 2.º retângulo a 0,1167 m: (0,1167 + 0,1167) / 2 = 0,1167 (a alma da barra 26 do .GRE do TQS)
    assert com[-0.0776] == pytest.approx((0.1167 + 0.1167) / 2)
    # a vizinha só serve de vizinha: não entra na saída, e as outras não mudam
    assert set(com) == set(COORDS_1)
    assert com[-0.1943] == pytest.approx(sem[-0.1943]) == pytest.approx((0.5033 + 0.1167) / 2)
    assert com[-0.6976] == pytest.approx(I)


def test_largura_sem_vizinhas_e_a_da_d1391():
    # sem `vizinhas`, o mesmo de antes (D-1391, OBRA-3 L103)
    cs = [2.33, 2.82, 2.91, 3.00, 3.08, 3.57]
    assert tl.larguras_das_vigotas(cs, I) == tl.larguras_das_vigotas(cs, I, vizinhas=())


def test_vizinhas_de_outro_retangulo_pela_sobreposicao():
    viz = lpr._vizinhas_de_outro_retangulo(COORDS_1, COORDS_1 + COORDS_2, TRECHOS)
    # as do 2.º retângulo correm ao lado: sobreposição 37,386 − 32,626 = 4,76 m da mais curta (4,76 m) = 100 %
    assert sorted(viz) == sorted(COORDS_2)
    # uma vigota de outro retângulo com 1 m de comprimento (a mais curta das duas) que corre ao lado em só 0,4 m
    # (37,386 − 36,986): 40 % < 50 %, não é vizinha
    trechos = {**TRECHOS, 2.0: [(36.986, 37.986, 10, 10)]}
    assert 2.0 not in lpr._vizinhas_de_outro_retangulo(COORDS_1, COORDS_1 + [2.0], trechos)
    # com 0,6 m de sobreposição em 1 m (60 %), é
    trechos = {**TRECHOS, 2.0: [(36.786, 37.786, 10, 10)]}
    assert 2.0 in lpr._vizinhas_de_outro_retangulo(COORDS_1, COORDS_1 + [2.0], trechos)


def test_vizinha_de_outro_retangulo_na_largura_da_l210():
    viz = lpr._vizinhas_de_outro_retangulo(COORDS_1, COORDS_1 + COORDS_2, TRECHOS)
    w = tl.larguras_das_vigotas(COORDS_1, I, viz)
    assert w[-0.0776] == pytest.approx(0.1167)
    # V da justaposta = V por metro da linha × largura: 67,5 kN/m × 0,1167 = 7,9 kN (a barra da grelha, 11,67 cm,
    # tem 7,88 kN no ELU); antes 67,5 × 0,3034 = 20,5 kN
    assert 67.51 * w[-0.0776] == pytest.approx(7.88, abs=0.01)
