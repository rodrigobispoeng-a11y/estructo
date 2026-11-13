"""U.12a: curvas 2D da interação (pyqtgraph, MIT; D-233): Mx-My no N da combinação e N-M no plano do momento.

Sem cálculo próprio: recebe as curvas de `estructo.pilares.vista` e os pontos solicitantes, já na unidade da tela.
O ponto de 1ª ordem aparece vazado e a seta da 2ª ordem vai dele ao ponto com Md,tot.
"""
from __future__ import annotations

import math

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from estructo_ui.tema import CORES

pg.setConfigOptions(antialias=True, background=CORES.fundo_vista, foreground=CORES.texto)


def _cor(hexa: str, alfa: int = 255) -> QColor:
    c = QColor(hexa)
    c.setAlpha(alfa)
    return c


class GraficoInteracao(pg.PlotWidget):
    """Curva fechada da resistência, preenchida, com os pontos solicitantes e a seta da 2ª ordem."""

    def __init__(self, titulo: str, rotulo_x: str, rotulo_y: str, aspecto_igual: bool, parent=None) -> None:
        super().__init__(parent)
        self.setTitle(titulo, color=CORES.texto, size="11pt")
        self.setLabel("bottom", rotulo_x)
        self.setLabel("left", rotulo_y)
        self.showGrid(x=True, y=True, alpha=0.18)
        self.setAspectLocked(aspecto_igual)
        self.setMenuEnabled(False)
        self.getPlotItem().hideButtons()
        for eixo in ("bottom", "left"):
            self.getAxis(eixo).setPen(pg.mkPen(CORES.borda_forte))
            self.getAxis(eixo).setTextPen(pg.mkPen(CORES.texto_secundario))
        self.itens: dict[str, object] = {}

    def mostrar(self, x: np.ndarray, y: np.ndarray, pontos: list[tuple], rotulos_eixos=None) -> None:
        """`pontos` = [(rótulo, x1, y1, x, y, ok, selecionado), ...]."""
        self.clear()
        self.itens = {}
        if rotulos_eixos is not None:
            self.setLabel("bottom", rotulos_eixos[0])
            self.setLabel("left", rotulos_eixos[1])
        zero = pg.mkPen(_cor(CORES.borda_forte), width=1)
        self.addItem(pg.InfiniteLine(0.0, angle=90, pen=zero))
        self.addItem(pg.InfiniteLine(0.0, angle=0, pen=zero))
        if x.size:
            curva = pg.PlotDataItem(x, y, pen=pg.mkPen(CORES.petroleo, width=2.4))
            self._preencher_poligono(x, y)
            self.addItem(curva)
            self.itens["curva"] = curva
        for rot, x1, y1, xt, yt, ok, sel in pontos:
            cor = CORES.verde_ok if ok else CORES.vermelho
            if (x1, y1) != (xt, yt):
                linha = pg.PlotDataItem([x1, xt], [y1, yt], pen=pg.mkPen(CORES.ambar, width=2))
                self.addItem(linha)
                ang = math.degrees(math.atan2(-(yt - y1), xt - x1))   # ArrowItem: ângulo na tela (y para baixo)
                seta = pg.ArrowItem(pos=(xt, yt), angle=180 + ang, headLen=13, tipAngle=32, brush=CORES.ambar,
                                    pen=pg.mkPen(CORES.ambar))
                self.addItem(seta)
                self.addItem(pg.ScatterPlotItem([x1], [y1], size=8, pen=pg.mkPen(CORES.texto_secundario, width=1.5),
                                                brush=pg.mkBrush(CORES.fundo_vista)))
            self.addItem(pg.ScatterPlotItem([xt], [yt], size=13 if sel else 9,
                                            pen=pg.mkPen(CORES.texto if sel else cor, width=1.5 if sel else 1),
                                            brush=pg.mkBrush(cor)))
            texto = pg.TextItem(rot, color=cor, anchor=(0, 1.1))
            texto.setPos(xt, yt)
            self.addItem(texto)
        self.autoRange(padding=0.08)

    def _preencher_poligono(self, x, y) -> None:
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QPolygonF
        from PySide6.QtWidgets import QGraphicsPolygonItem
        poli = QGraphicsPolygonItem(QPolygonF([QPointF(float(a), float(b)) for a, b in zip(x, y)]))
        poli.setBrush(pg.mkBrush(_cor(CORES.petroleo, 34)))
        poli.setPen(pg.mkPen(None))
        poli.setZValue(-5)
        self.addItem(poli)
        self.itens["preenchimento"] = poli


def nova_mx_my(parent=None) -> GraficoInteracao:
    return GraficoInteracao("Curva Mx-My no N da combinação", "My", "Mx", True, parent)


def nova_n_m(parent=None) -> GraficoInteracao:
    g = GraficoInteracao("Curva N-M no plano do momento", "M", "N", False, parent)
    g.getPlotItem().getViewBox().setDefaultPadding(0.06)
    g.getPlotItem().getViewBox().invertY(False)
    g.setCursor(Qt.CursorShape.CrossCursor)
    return g
