"""GD.13 (14/12/2026): abrir a folha no editor mais depressa, com o mesmo desenho.

- `Molde.grupo` monta as cópias filhas do grupo pela receita lida uma vez: mesmos itens, na mesma ordem, com a mesma
  geometria, caneta, pincel e transformação na cena, e a mesma caixa do grupo que o `addToGroup` de antes dava.
"""
from __future__ import annotations

import random

import pytest

pytest.importorskip("PySide6")


def _itens():
    from PySide6.QtCore import QLineF, QPointF, Qt
    from PySide6.QtGui import QBrush, QPainterPath, QPen, QPolygonF, QTransform
    from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsPathItem, QGraphicsPolygonItem
    rnd = random.Random(7)
    itens = []
    for k in range(300):
        x, y = rnd.uniform(-50, 50), rnd.uniform(-30, 30)
        if k % 3 == 0:
            p = QPainterPath()
            p.addRect(x, y, 3, 2)
            it = QGraphicsPathItem(p)
            it.setBrush(QBrush(Qt.BrushStyle.BDiagPattern if k % 2 else Qt.BrushStyle.SolidPattern))
        elif k % 3 == 1:
            it = QGraphicsLineItem(QLineF(x, y, x + 5, y + 1))
        else:
            it = QGraphicsPolygonItem(QPolygonF([QPointF(x, y), QPointF(x + 2, y), QPointF(x, y + 4)]))
        it.setPen(QPen(Qt.GlobalColor.red if k % 5 else Qt.GlobalColor.black, 0.35 * (k % 4)))
        if k % 7 == 0:
            it.setTransform(QTransform().translate(1, 2).rotate(15))
        itens.append(it)
    return itens


def _assinatura(item):
    from PySide6.QtGui import QBrush, QPainterPath
    from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsPathItem
    tipo = type(item)
    if isinstance(item, QGraphicsLineItem):
        # GD.17 (15/12/2026): a cópia desenha a linha como o caminho do mesmo segmento, sem pincel (mesma imagem)
        tipo, geo, pincel = QGraphicsPathItem, QPainterPath(item.line().p1()), QBrush()
        geo.lineTo(item.line().p2())
    else:
        geo = item.path() if isinstance(item, QGraphicsPathItem) else item.polygon()
        pincel = item.brush()
    # o `addToGroup` passava a translação da transformação para a posição; o que vale no desenho é a composta
    return (tipo, geo, pincel, item.pen(), item.sceneTransform())


def test_grupo_pela_receita_igual_ao_de_antes():
    from PySide6.QtWidgets import QApplication, QGraphicsItemGroup
    QApplication.instance() or QApplication([])
    from estructo_ui.folha import desenho_vista as dv
    itens = _itens()
    antes = QGraphicsItemGroup()
    for i in itens:
        antes.addToGroup(dv._clone(i))
    molde = dv.Molde(itens)
    for _ in range(2):                         # a 2ª cópia sai da receita guardada
        depois = molde.grupo()
        assert depois.boundingRect() == antes.boundingRect()
        a, b = antes.childItems(), depois.childItems()
        assert len(a) == len(b) == len(itens)
        assert [_assinatura(x) for x in a] == [_assinatura(x) for x in b]
        assert all(x.parentItem() is depois for x in b)


def test_caixa_preparada_igual_a_dos_filhos():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo_ui.folha import desenho_vista as dv
    itens = _itens()
    molde = dv.Molde(itens)
    molde.preparar()
    g = molde.grupo()
    assert g.boundingRect() == g.childrenBoundingRect()
