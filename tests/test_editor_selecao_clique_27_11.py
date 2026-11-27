"""Pedido do Eng. Rodrigo (27/11/2026 12h12 Cuiabá): «melhore a forma de seleção de armaduras: às vezes tenho que
clicar mais de uma vez sobre um ferro para ele selecionar».

Causa: o clique escolhia o item de cima no pixel pela forma do Qt, que engorda o traço pela caneta, sem olhar se o
objeto é selecionável. No editor de armaduras só ferros e os textos deles se selecionam; o contorno da peça fica a um
cobrimento do ferro (2,5 cm, meio milímetro a 1:50, poucos pixels na tela) e vem depois no documento (desenhado por
cima). O clique sobre o ferro escolhia o contorno, a seleção o descartava, e nada ficava selecionado.

Oráculo à mão: ferro F1 de (0; 0) a (2; 0), contorno L de (−0,5; 0,015) a (2,5; 0,015), documento a 1:50. O clique no
pixel de (1,0; 0,0), sobre o ferro, seleciona F1 no primeiro clique; o clique no pixel de (1,0; 0,015), sobre o
contorno mas a menos de 5 px do ferro, também seleciona F1 (o contorno não se seleciona no editor de armaduras); com
F2 em y = −0,30, o clique a 1 cm de cada um pega aquele.
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro


Y_CONTORNO = 0.015            # 1,5 cm: uns 3 a 4 px no enquadramento do teste (800 × 600)


def _doc():
    objs = [dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1), id="F1"),
            dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, -0.30), (2.0, -0.30)], marca=2), id="F2"),
            dd.ObjetoDesenho(221, primitiva=Primitiva("Linha", [(-0.5, Y_CONTORNO), (2.5, Y_CONTORNO)]), id="L")]
    return dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, objetos=objs,
                               niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(221, "Contorno")])


@pytest.fixture
def vista(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    v = VistaDocumento(_doc())
    v.so_armaduras = True
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    v.enquadrar()
    return v


def _clique(v, x, y):
    pos = QPointF(v.canvas.mapFromScene(QPointF(x, y)))
    v.selecionar([])
    v.clique_esquerdo(pos)
    if v._caixa is not None:                   # clique sem arrasto no vazio: solta e limpa
        v.soltar_caixa(pos)
    return list(v.selecionados)


def test_clique_sobre_o_ferro_ao_lado_do_contorno_seleciona_de_primeira(vista):
    assert _clique(vista, 1.0, 0.0) == ["F1"]
    assert Y_CONTORNO * vista._escala < 5.0                # o contorno fica a menos do raio do clique do ferro
    assert _clique(vista, 1.0, Y_CONTORNO) == ["F1"]       # o contorno não se seleciona: vale o ferro mais perto


def test_entre_dois_ferros_vale_o_mais_perto(vista):
    assert _clique(vista, 1.0, -0.29) == ["F2"]
    assert _clique(vista, 1.0, -0.01) == ["F1"]


def test_clique_longe_de_tudo_nao_seleciona(vista):
    assert _clique(vista, 1.0, 1.0) == []
