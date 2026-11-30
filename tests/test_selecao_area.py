"""Seleção por área (fatia 4 do 3D estilo Trimble, 28/11/2026).

Oráculos à mão. Câmera ortogonal de cima com a matriz diag(0,1; 0,1; 0,1; 1): x do mundo de −10 a 10 vira pixel
(x/10 + 1) · 100 numa tela de 200 × 200. Pilar A de x, y = 0 a 1 → pixels 100 a 110; B de 1 a 3 → 110 a 130.
Triângulo (0,0), (10,0), (0,10) e o retângulo (6,6)–(8,8): as caixas envolventes se sobrepõem, mas o canto (6,6) tem
x + y = 12 > 10, fora da hipotenusa: não cruza.
"""
from __future__ import annotations

import numpy as np
import pytest

from estructo.geometria.selecao_area import (CRUZAMENTO, JANELA, cruza, dentro, escolher_por_area, fecho_convexo,
                                             modo_do_arrasto, projetar, retangulo)
from estructo.geometria.solidos import Prisma

M = np.diag([0.1, 0.1, 0.1, 1.0])


def _quadrado(eid, x0, y0, x1, y1, z0=0.0, z1=3.0):
    return Prisma(f"{eid}:0", eid, "Pilar", "t", 1, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z0=z0, z1=z1)


def test_modo_pelo_sentido_do_arrasto():
    assert modo_do_arrasto(10, 50) == JANELA and modo_do_arrasto(50, 10) == CRUZAMENTO
    assert retangulo((50, 5), (10, 40)) == (10, 5, 50, 40)


def test_projecao_ortogonal():
    pix, frente = projetar(np.array([[0.0, 0.0, 0.0], [1.0, -2.0, 5.0]]), M, 200, 200)
    assert frente.all()
    assert pix.ravel().tolist() == pytest.approx([100.0, 100.0, 110.0, 80.0])


def test_ponto_atras_da_camera_nao_projeta():
    m = np.zeros((4, 4))
    m[0, 0] = m[1, 1] = 1.0
    m[3, 2] = -1.0                               # w = −z: perspectiva olhando para −z
    _pix, frente = projetar(np.array([[0.0, 0.0, -2.0], [0.0, 0.0, 2.0]]), m, 100, 100)
    assert frente.tolist() == [True, False]


def test_fecho_e_cruzamento_com_eixo_separador():
    tri = np.array([[0.0, 0.0], [10.0, 0.0], [0.0, 10.0], [2.0, 2.0]])
    assert len(fecho_convexo(tri)) == 3
    assert not cruza(tri, (6, 6, 8, 8))           # caixas se sobrepõem, triângulo não
    assert cruza(tri, (4, 4, 8, 8))               # (4, 4): 8 < 10, dentro
    assert cruza(tri, (-5, -5, 20, 20))           # retângulo engole
    assert cruza(tri, (1, 1, 2, 2))               # retângulo dentro do triângulo
    assert cruza(np.array([[0.0, 0.0], [10.0, 10.0]]), (4, 4, 6, 6))     # segmento
    assert not cruza(np.array([[0.0, 0.0], [10.0, 0.0]]), (4, 1, 6, 3))
    assert dentro(tri, (0, 0, 10, 10)) and not dentro(tri, (0, 0, 9, 10))


def test_janela_so_inteiros_cruzamento_os_que_tocam():
    grupos = {"A": [_quadrado("A", 0, 0, 1, 1)], "B": [_quadrado("B", 1, 0, 3, 1)],
              "C": [_quadrado("C", -9, -9, -8, -8)]}
    ret = (95, 95, 115, 115)
    assert escolher_por_area(grupos, M, 200, 200, ret, JANELA) == ["A"]
    assert escolher_por_area(grupos, M, 200, 200, ret, CRUZAMENTO) == ["A", "B"]
    # elemento com duas peças: a janela pede as duas dentro
    grupos2 = {"V": [_quadrado("V", 0, 0, 1, 1), _quadrado("V", 4, 0, 5, 1)]}
    assert escolher_por_area(grupos2, M, 200, 200, ret, JANELA) == []
    assert escolher_por_area(grupos2, M, 200, 200, ret, CRUZAMENTO) == ["V"]
    with pytest.raises(ValueError):
        escolher_por_area(grupos, M, 200, 200, ret, "laço")
