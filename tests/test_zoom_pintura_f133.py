"""IU.F133 (19/12/2026, 60 FPS no zoom): a pintura da tela inteira com menos chamadas, os mesmos pixels.

- Texto Romans com caneta de 1 px (cosmética), suavizado, na tela: os traços num caminho só, uma chamada por texto. Oráculo: o mesmo
  texto pintado traço a traço (`drawPolyline`, como antes), em várias escalas, rotações, cores e textos com letras
  fechadas e pontos; imagens iguais pixel a pixel. Com caneta larga o caminho juntaria os traços que se cruzam: ela
  continua traço a traço (conferido também).
- Grade: todas as linhas numa chamada. Oráculo: a grade pintada linha a linha (o laço de antes, escrito aqui).
"""
from __future__ import annotations

import math

import pytest

TEXTOS = ["L12\nh=12", "V403 (19x60)", "P8 30x30\nNASCE", "0,5% ÁGUA → ø8 c/15", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
          "abcdefghijklmnopqrstuvwxyz 0123456789 .:;,!?'\"()[]{}+-*/=<>%&@#"]
VISTAS = [(6.0, 0.0), (1.7, 0.0), (13.3, 17.0), (3.1, -90.0), (0.9, 33.0)]


def _item(texto, cor, espessura=None):
    from PySide6.QtGui import QBrush, QColor, QFont
    from estructo.desenho.fonte_romans import NOME_NA_TELA
    from estructo_ui.desenho2d.texto_romans import TextoCad
    t = TextoCad(texto)
    fonte = QFont(NOME_NA_TELA)
    fonte.setPointSizeF(2.5)
    t.setFont(fonte)
    t.setBrush(QBrush(QColor(cor)))
    t.espessura_papel = espessura
    return t


def _imagem(item, escala, giro, suave=True):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyleOptionGraphicsItem
    img = QImage(700, 500, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.white)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, suave)
    p.translate(350.3, 250.7)
    p.rotate(giro)
    p.scale(escala, -escala)
    p.scale(1.0, -1.0)
    item.paint(p, QStyleOptionGraphicsItem(), None)
    p.end()
    return bytes(img.constBits())


@pytest.mark.parametrize("espessura", [None, (0.35, 2.5)])
def test_texto_num_caminho_igual_ao_traco_a_traco(qtbot, monkeypatch, espessura):
    from estructo_ui.desenho2d import texto_romans as tr
    pintados = 0
    for texto in TEXTOS:
        for cor in ("#000000", "#3A6EA5", "#E0E0E0"):
            for escala, giro in VISTAS:
                for suave in (True, False):
                    monkeypatch.setattr(tr, "TRACOS_NUM_CAMINHO", False)
                    antes = _imagem(_item(texto, cor, espessura), escala, giro, suave)
                    monkeypatch.setattr(tr, "TRACOS_NUM_CAMINHO", True)
                    item = _item(texto, cor, espessura)
                    depois = _imagem(item, escala, giro, suave)
                    assert depois == antes, (texto, cor, escala, giro, suave)
                    assert (item._caminho_pronto is not None) == (espessura is None and suave)
                    pintados += antes != bytes(len(antes) * [255])
    assert pintados > 100            # as imagens têm o texto (não comparar branco com branco)


def test_caminho_segue_o_texto(qtbot):
    from estructo_ui.desenho2d import texto_romans as tr
    assert tr.TRACOS_NUM_CAMINHO
    t = _item("L1", "#000000")
    _imagem(t, 6.0, 0.0)
    primeiro = t._caminho_pronto
    t.setText("L1234")
    assert _imagem(t, 6.0, 0.0) == _imagem(_item("L1234", "#000000"), 6.0, 0.0)
    assert t._caminho_pronto is not primeiro


def test_grade_numa_chamada_igual_linha_a_linha(qtbot):
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPen, QTransform
    from estructo_ui.planta import VistaPlanta
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)

    def linha_a_linha(painter, retangulo):          # o laço de antes do IU.F133
        cores = vista.cores
        passo = vista.passo_da_grade()
        x0, x1, y0, y1 = retangulo.left(), retangulo.right(), retangulo.top(), retangulo.bottom()
        for cor, p in ((cores["grade"], passo), (cores["grade_forte"], passo * 5)):
            painter.setPen(QPen(QColor(cor), 0))
            i0, i1 = math.floor(x0 / p) - 1, math.ceil(x1 / p) + 1
            j0, j1 = math.floor(y0 / p) - 1, math.ceil(y1 / p) + 1
            if (i1 - i0) + (j1 - j0) > 2000:
                continue
            for i in range(i0, i1 + 1):
                painter.drawLine(QPointF(i * p, y0), QPointF(i * p, y1))
            for j in range(j0, j1 + 1):
                painter.drawLine(QPointF(x0, j * p), QPointF(x1, j * p))
        for cor, a, b in ((cores["x"], QPointF(retangulo.left(), 0.0), QPointF(retangulo.right(), 0.0)),
                          (cores["y"], QPointF(0.0, retangulo.top()), QPointF(0.0, retangulo.bottom()))):
            caneta = QPen(QColor(cor), 1.2)
            caneta.setCosmetic(True)
            painter.setPen(caneta)
            painter.drawLine(a, b)

    for chave in ("grade", "grade_forte", "x", "y"):
        assert vista.cores_da_grade()[chave] == vista.cores[chave]
    for escala in (3.7, 14.2, 55.0, 230.0):
        vista._escala = escala
        retangulo = QRectF(-12.3, -7.9, 1100 / escala, 700 / escala)
        imagens = []
        for pintar in (linha_a_linha, vista.desenhar_grade):
            img = QImage(1100, 700, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(Qt.GlobalColor.white)
            p = QPainter(img)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setTransform(QTransform.fromScale(escala, -escala) * QTransform.fromTranslate(12.3 * escala, 700 - 7.9 * escala))
            pintar(p, retangulo)
            p.end()
            imagens.append(bytes(img.constBits()))
        assert imagens[0] == imagens[1], escala
        assert imagens[0] != bytes(len(imagens[0]) * [255])
