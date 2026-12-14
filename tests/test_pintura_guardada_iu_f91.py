"""IU.F91 (14/12/2026, «Cortar os tempos do modelador»): o texto Romans e a figura da planta guardam o que a pintura lê.

Oráculo: um item novo, feito do zero com o mesmo texto, fonte, cor e caixa, pinta a mesma imagem, pixel a pixel, que
o item que já foi pintado e depois teve o texto, a fonte, a cor ou o caminho trocados.
"""
from __future__ import annotations


def _imagem(item):
    from PySide6.QtGui import QColor, QImage, QPainter, QTransform
    from PySide6.QtWidgets import QStyleOptionGraphicsItem
    img = QImage(240, 80, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("#000000"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setTransform(QTransform().translate(10, 10).scale(1.3, 1.3))
    item.paint(p, QStyleOptionGraphicsItem(), None)
    p.end()
    return img


def _texto(texto, tamanho, cor):
    from PySide6.QtGui import QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    from estructo_ui.desenho2d.texto_romans import TextoCad
    t = TextoCad(texto)
    f = QFont(NOME_NA_TELA)
    f.setPointSizeF(tamanho)
    t.setFont(f)
    t.setBrush(QColor(cor))
    return t


def test_texto_trocado_pinta_igual_ao_novo(qtbot):
    from PySide6.QtGui import QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    t = _texto("V228", 10, "#ffffff")
    _imagem(t)                                         # guarda traços e caneta
    t.setText("P12\nh=12")
    assert _imagem(t) == _imagem(_texto("P12\nh=12", 10, "#ffffff"))
    f = QFont(NOME_NA_TELA)
    f.setPointSizeF(14)
    t.setFont(f)
    assert _imagem(t) == _imagem(_texto("P12\nh=12", 14, "#ffffff"))
    t.setBrush(QColor("#ff0000"))
    assert _imagem(t) == _imagem(_texto("P12\nh=12", 14, "#ff0000"))
    t.espessura_papel = (0.35, 2.5)
    novo = _texto("P12\nh=12", 14, "#ff0000")
    novo.espessura_papel = (0.35, 2.5)
    assert _imagem(t) == _imagem(novo)
    t.centrar_linhas = True
    novo.centrar_linhas = True
    assert _imagem(t) == _imagem(novo)
    assert t.boundingRect() == novo.boundingRect()


def test_texto_fora_da_romans_pinta_como_o_qt(qtbot):
    from PySide6.QtGui import QColor, QFont
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    t = _texto("V228", 10, "#ffffff")
    _imagem(t)
    t.setFont(QFont("Arial", 10))
    q = QGraphicsSimpleTextItem("V228")
    q.setFont(QFont("Arial", 10))
    q.setBrush(QColor("#ffffff"))
    assert _imagem(t) == _imagem(q)


def test_caixa_da_figura_guardada_segue_o_caminho(qtbot):
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainterPath
    from estructo import planta as pl
    from estructo_ui.planta.comum import _ItemFigura
    f = pl.Figura(elemento_id="P1", tipo="Pilar", nome="P1", camada="ativo",
                  contornos=(((0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)),))
    item = _ItemFigura(f)
    assert item.boundingRect() == item.path().boundingRect().united(item.shape().boundingRect())
    c = QPainterPath()
    c.addRect(QRectF(-1.0, -2.0, 5.0, 3.0))
    item.setPath(c)
    assert item.boundingRect() == c.boundingRect().united(item.shape().boundingRect())
