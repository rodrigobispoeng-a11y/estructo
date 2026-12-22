"""IU.F128 (16/12/2026, cortar os tempos do modelador): o texto Romans da tela guarda a caixa e a caneta prontas (sem ler
o texto, a fonte e o pincel a cada pedido do Qt); `setText`, `setFont` e `setBrush` as esquecem.

Oráculos: a caixa conferida pelo caminho de antes (`_caixa_conferida`, texto e fonte lidos na hora) e a pintura de um
item novo, montado do zero com o mesmo texto, fonte, pincel e espessura (imagens iguais pixel a pixel)."""
from __future__ import annotations

import pytest


def _item(texto="L12\nh=12", tamanho=2.5, cor="#123456"):
    from PySide6.QtGui import QBrush, QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    from estructo_ui.desenho2d.texto_romans import TextoCad
    t = TextoCad(texto)
    fonte = QFont(NOME_NA_TELA)
    fonte.setPointSizeF(tamanho)
    t.setFont(fonte)
    t.setBrush(QBrush(QColor(cor)))
    return t


def _imagem(item):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyleOptionGraphicsItem
    img = QImage(160, 90, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.white)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(10, 10)
    p.scale(6.0, 6.0)
    item.paint(p, QStyleOptionGraphicsItem(), None)
    p.end()
    return img


def test_caixa_pronta_segue_texto_e_fonte(qtbot):
    from PySide6.QtGui import QFont
    t = _item()
    assert t.boundingRect() == t._caixa_conferida()
    assert t._caixa_pronta is not None
    r = t.boundingRect()
    r.adjust(0, 0, 5, 5)                         # mexer na caixa devolvida não muda a guardada
    assert t.boundingRect() == t._caixa_conferida()
    t.setText("L12\nh=12\nmais uma linha")
    assert t._caixa_pronta is None
    assert t.boundingRect() == t._caixa_conferida() == _item("L12\nh=12\nmais uma linha").boundingRect()
    fonte = QFont(t.font())
    fonte.setPointSizeF(4.0)
    t.setFont(fonte)
    assert t.boundingRect() == _item("L12\nh=12\nmais uma linha", tamanho=4.0).boundingRect()
    outra = _item()
    outra.setFont(QFont("Arial", 9))             # fonte que não é a Romans: a caixa do Qt
    assert outra.boundingRect() == outra._caixa_conferida()


@pytest.mark.parametrize("mudar", ["pincel", "texto", "fonte", "espessura", "centrar"])
def test_pintura_igual_a_de_um_item_novo(qtbot, mudar):
    from PySide6.QtGui import QBrush, QColor, QFont
    t = _item()
    _imagem(t)                                    # caneta e traços guardados
    if mudar == "pincel":
        t.setBrush(QBrush(QColor("#ff0000")))
        novo = _item(cor="#ff0000")
    elif mudar == "texto":
        t.setText("V423 (20x60)")
        novo = _item("V423 (20x60)")
    elif mudar == "fonte":
        fonte = QFont(t.font())
        fonte.setPointSizeF(3.5)
        t.setFont(fonte)
        novo = _item(tamanho=3.5)
    elif mudar == "espessura":
        t.espessura_papel = (0.35, 2.5)
        novo = _item()
        novo.espessura_papel = (0.35, 2.5)
    else:
        t.centrar_linhas = True
        novo = _item()
        novo.centrar_linhas = True
    assert _imagem(t) == _imagem(novo)
    assert _imagem(t) != _imagem(_item())        # a mudança aparece (a comparação vê diferença)
