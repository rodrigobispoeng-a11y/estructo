"""U.12b: seção no ELU com o plano de deformação e as tensões (pyqtgraph) e deformada do método geral.

Sem cálculo próprio: desenha `vista.CenaSecao` (tensão do concreto numa grade, barras com a tensão do aço e a linha
neutra) e `vista.DeformadaLance` (deslocamento e momentos de 1ª ordem e total ao longo da altura).
"""
from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QPolygonF
from PySide6.QtWidgets import QGraphicsPolygonItem, QHBoxLayout, QLabel, QWidget

from estructo.pilares.vista import CenaSecao, DeformadaLance
from estructo_ui.tema import CORES


def _fmt(v: float, casas: int = 2) -> str:
    return f"{v:,.{casas}f}".replace(",", " ").replace(".", ",")


class SecaoTensoes(QWidget):
    """Seção desenhada (pyqtgraph) e, ao lado, os valores de deformação e tensão."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        self.grafico = _GraficoSecao()
        self.info = QLabel()
        self.info.setFixedWidth(280)
        self.info.setWordWrap(True)
        self.info.setAlignment(pg.QtCore.Qt.AlignmentFlag.AlignTop)
        self.info.setContentsMargins(8, 8, 8, 8)
        linha.addWidget(self.grafico, 1)
        linha.addWidget(self.info)

    def mostrar(self, cena: CenaSecao | None, titulo: str = "") -> None:
        self.grafico.mostrar(cena, titulo)
        if cena is None:
            self.info.setText("")
            return
        pico = cena.sigma_c_max
        sig = [b.sigma for b in cena.barras] or [0.0]
        self.info.setText(
            f"<b>Plano de deformação (ELU)</b><br>ε = {_fmt(cena.plano.e0 * 1000, 3)}‰ "
            f"+ {_fmt(cena.plano.phi_x * 1000, 3)}‰/m·y + {_fmt(cena.plano.phi_y * 1000, 3)}‰/m·x<br><br>"
            f"εc,máx = {_fmt(cena.eps_c_max * 1000)}‰<br>εs,mín = {_fmt(cena.eps_s_min * 1000)}‰<br>"
            f"σc,máx = {_fmt(pico / 1000)} MPa<br>σs: de {_fmt(min(sig) / 1000, 0)} a {_fmt(max(sig) / 1000, 0)} MPa"
            f"<br><br><span style='color:{CORES.texto_secundario}'>Concreto em cor pela tensão; barras em petróleo "
            f"comprimidas e em vermelho tracionadas; linha neutra tracejada quando corta a seção. Compressão +.</span>")


class _GraficoSecao(pg.PlotWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAspectLocked(True)
        self.setMenuEnabled(False)
        self.getPlotItem().hideButtons()
        self.setLabel("bottom", "x (cm)")
        self.setLabel("left", "y (cm)")
        self.showGrid(x=True, y=True, alpha=0.12)
        self.imagem: pg.ImageItem | None = None
        mapa = pg.ColorMap([0.0, 0.5, 1.0], [QColor(CORES.fundo_vista), QColor("#8FCFC6"), QColor(CORES.petroleo_escuro)])
        self.mapa = mapa

    def mostrar(self, cena: CenaSecao | None, titulo: str = "") -> None:
        self.clear()
        self.setTitle(titulo, color=CORES.texto, size="10pt")
        if cena is None:
            aviso = pg.TextItem("Sem equilíbrio no ELU: o ponto está fora da superfície", color=CORES.vermelho,
                                anchor=(0.5, 0.5))
            self.addItem(aviso)
            return
        cm = 100.0
        s = cena.sigma_c
        pico = float(np.nanmax(s)) if np.any(s > 0) else 1.0
        img = np.where(np.isnan(s), 0.0, s / pico).T                  # ImageItem: [x, y]
        rgba = self.mapa.map(img.ravel(), mode="byte").reshape(img.shape + (4,))
        rgba[np.isnan(s).T, 3] = 0
        self.imagem = pg.ImageItem(rgba)
        dx = (cena.xs[1] - cena.xs[0]) * cm if len(cena.xs) > 1 else 1.0
        dy = (cena.ys[1] - cena.ys[0]) * cm if len(cena.ys) > 1 else 1.0
        self.imagem.setRect(cena.xs[0] * cm - dx / 2, cena.ys[0] * cm - dy / 2, len(cena.xs) * dx, len(cena.ys) * dy)
        self.addItem(self.imagem)
        for anel in cena.contornos:
            poli = QGraphicsPolygonItem(QPolygonF([QPointF(float(x) * cm, float(y) * cm) for x, y in anel]))
            poli.setPen(pg.mkPen(CORES.texto, width=2))
            self.addItem(poli)
        for (xa, ya), (xb, yb) in cena.linha_neutra:
            self.addItem(pg.PlotDataItem([xa * cm, xb * cm], [ya * cm, yb * cm],
                                         pen=pg.mkPen(CORES.vermelho, width=2, style=pg.QtCore.Qt.PenStyle.DashLine)))
        x_dir = float(np.vstack(cena.contornos)[:, 0].max()) * cm + 3.0
        extremas = set()
        if cena.barras:
            extremas = {min(range(len(cena.barras)), key=lambda i: cena.barras[i].sigma),
                        max(range(len(cena.barras)), key=lambda i: cena.barras[i].sigma)}
        for i, b in enumerate(cena.barras):
            cor = CORES.petroleo_escuro if b.sigma >= 0 else CORES.vermelho
            self.addItem(pg.ScatterPlotItem([b.x * cm], [b.y * cm], size=max(b.bitola_mm * 0.9, 8),
                                            pen=pg.mkPen(CORES.texto, width=1), brush=pg.mkBrush(cor)))
            if i in extremas:                          # só as barras de maior e de menor tensão, sem encavalar
                t = pg.TextItem(f"σs = {_fmt(b.sigma / 1000, 0)} MPa", color=cor, anchor=(0, 0.5),
                                fill=pg.mkBrush(255, 255, 255, 210))
                t.setPos(x_dir, b.y * cm)                 # fora da seção, na altura da barra
                self.addItem(pg.PlotDataItem([b.x * cm, x_dir], [b.y * cm, b.y * cm],
                                             pen=pg.mkPen(cor, width=1, style=pg.QtCore.Qt.PenStyle.DotLine)))
                self.addItem(t)
        self.autoRange(padding=0.12)


class DeformadaGrafico(QWidget):
    """Deslocamento de 2ª ordem e momentos (1ª ordem e total) ao longo da altura do lance."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        self.desloc = pg.PlotWidget()
        self.momento = pg.PlotWidget()
        for g, rx in ((self.desloc, "deslocamento (mm)"), (self.momento, "momento")):
            g.setMenuEnabled(False)
            g.getPlotItem().hideButtons()
            g.showGrid(x=True, y=True, alpha=0.15)
            g.setLabel("bottom", rx)
            g.setLabel("left", "altura (m)")
            linha.addWidget(g)
        self.momento.addLegend(offset=(10, 10))

    def mostrar(self, d: DeformadaLance | None, fator: float = 1.0, un_m: str = "kN·m") -> None:
        self.desloc.clear()
        self.momento.clear()
        if d is None:
            self.desloc.setTitle("Sem análise pelo método geral para esta combinação", color=CORES.texto_secundario)
            self.momento.setTitle("")
            return
        r = d.resultado
        x = np.asarray(r.x)
        y = np.asarray(r.y) * 1000.0
        self.desloc.setTitle(f"Deslocamento de 2ª ordem, sem a imperfeição ({d.nome}, {d.direcao})", color=CORES.texto, size="10pt")
        self.desloc.addItem(pg.InfiniteLine(0.0, angle=90, pen=pg.mkPen(CORES.borda_forte)))
        self.desloc.plot(y, x, pen=pg.mkPen(CORES.petroleo, width=2.5), symbol="o", symbolSize=4,
                         symbolBrush=CORES.petroleo, symbolPen=None)
        k = int(np.argmax(np.abs(y)))
        t = pg.TextItem(f"{_fmt(y[k])} mm", color=CORES.petroleo_escuro, anchor=(1.05, 1.1))
        t.setPos(y[k], x[k])
        self.desloc.addItem(t)
        self.momento.setTitle(f"{d.direcao}: 1ª ordem e total (método geral)", color=CORES.texto, size="10pt")
        self.momento.setLabel("bottom", f"{d.direcao} ({un_m})")
        self.momento.addItem(pg.InfiniteLine(0.0, angle=90, pen=pg.mkPen(CORES.borda_forte)))
        self.momento.plot(d.m1() * fator, x, pen=pg.mkPen(CORES.texto_secundario, width=2,
                                                          style=pg.QtCore.Qt.PenStyle.DashLine), name="1ª ordem")
        self.momento.plot(np.asarray(r.momento) * fator, x, pen=pg.mkPen(CORES.ambar, width=2.5),
                          name="total (com a 2ª ordem)")
        km = int(np.argmax(np.abs(r.momento)))
        t2 = pg.TextItem(f"{_fmt(r.momento[km] * fator)} {un_m}", color=CORES.ambar, anchor=(1.05, 1.1))
        t2.setPos(r.momento[km] * fator, x[km])
        self.momento.addItem(t2)
