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
from estructo_ui.pilares import mapas_cores
from estructo_ui.tema import CORES


def _fmt(v: float, casas: int = 2) -> str:
    return f"{v:,.{casas}f}".replace(",", " ").replace(".", ",")


class SecaoTensoes(QWidget):
    """Seção desenhada (pyqtgraph) e, ao lado, os valores de deformação e tensão."""

    def __init__(self, parent=None, mapa_cores: int = 0) -> None:
        super().__init__(parent)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        self.grafico = _GraficoSecao(mapa_cores=mapa_cores)
        self.info = QLabel()
        self.info.setFixedWidth(280)
        self.info.setWordWrap(True)
        self.info.setAlignment(pg.QtCore.Qt.AlignmentFlag.AlignTop)
        self.info.setContentsMargins(8, 8, 8, 8)
        linha.addWidget(self.grafico, 1)
        linha.addWidget(self.info)

    def mostrar(self, cena: CenaSecao | None, titulo: str = "", estado: str = "ELU", extremas: bool = True) -> None:
        self.grafico.mostrar(cena, titulo, extremas)
        if cena is None:
            self.info.setText("")
            return
        pico = cena.sigma_c_max
        sig = [b.sigma for b in cena.barras] or [0.0]
        self.info.setText(
            f"<b>Plano de deformação ({estado})</b><br>ε = {_fmt(cena.plano.e0 * 1000, 3)}‰ "
            f"+ {_fmt(cena.plano.phi_x * 1000, 3)}‰/m·y + {_fmt(cena.plano.phi_y * 1000, 3)}‰/m·x<br><br>"
            f"εc,máx = {_fmt(cena.eps_c_max * 1000)}‰<br>εs,mín = {_fmt(cena.eps_s_min * 1000)}‰<br>"
            f"σc,máx = {_fmt(pico / 1000)} MPa<br>σs: de {_fmt(min(sig) / 1000, 0)} a {_fmt(max(sig) / 1000, 0)} MPa"
            f"<br><br><span style='color:{CORES.texto_secundario}'>Concreto colorido pela tensão (escala ao lado, "
            f"isolinhas a 25, 50 e 75 % do pico), cinza onde está tracionado; LN = linha neutra; εc2 = início do "
            f"patamar do diagrama; barras em escala, escuras comprimidas e vermelhas tracionadas. Compressão +. Mapa "
            f"de cores: critério de Pilares.</span>")


class _GraficoSecao(pg.PlotWidget):
    """Seção em escala com o concreto colorido pela tensão (mapa do critério `pilares_mapa_cores_tensoes`), a
    escala de cores ao lado, isolinhas de tensão, a linha neutra, a linha do início do patamar (εc2) e as barras em
    tamanho real."""

    COR_TRACIONADA = "#E6E8E9"          # concreto tracionado (σc = 0 no ELU): cinza neutro, fora do mapa

    def __init__(self, parent=None, mapa_cores: int = 0) -> None:
        super().__init__(parent)
        self.setBackground(CORES.fundo_vista)
        self.setAspectLocked(True)
        self.setMenuEnabled(False)
        self.getPlotItem().hideButtons()
        self.setLabel("bottom", "x (cm)")
        self.setLabel("left", "y (cm)")
        self.showGrid(x=True, y=True, alpha=0.08)
        self.imagem: pg.ImageItem | None = None
        self.isolinhas: list = []
        self.indice_mapa = mapa_cores
        self.mapa = mapas_cores.mapa(mapa_cores)
        self.barra = pg.ColorBarItem(values=(0.0, 1.0), colorMap=self.mapa, interactive=False, width=14,
                                     label="σc (MPa)")
        self.getPlotItem().layout.addItem(self.barra, 2, 5)
        self._cena: CenaSecao | None = None
        self._titulo = ""

    def trocar_mapa(self, indice: int) -> None:
        self.indice_mapa = indice
        self.mapa = mapas_cores.mapa(indice)
        self.barra.setColorMap(self.mapa)
        self.mostrar(self._cena, self._titulo)

    def mostrar(self, cena: CenaSecao | None, titulo: str = "", rotular_extremas: bool = True) -> None:
        self._cena, self._titulo = cena, titulo
        self.clear()
        self.isolinhas = []
        self.setTitle(titulo, color=CORES.texto, size="10pt")
        if cena is None:
            self.barra.setVisible(False)
            aviso = pg.TextItem("Sem equilíbrio no ELU: o ponto está fora da superfície", color=CORES.vermelho,
                                anchor=(0.5, 0.5))
            self.addItem(aviso)
            return
        self.barra.setVisible(True)
        cm = 100.0
        s = cena.sigma_c / 1000.0                                       # MPa
        fora = np.isnan(s)
        pico = max(float(np.nanmax(s)) if np.any(~fora) else 0.0, cena.sigma_c_max / 1000.0, 1e-6)
        rel = np.clip(np.where(fora, 0.0, s / pico), 0.0, 1.0).T          # ImageItem: [x, y]
        rgba = self.mapa.map(rel.ravel(), mode="byte").reshape(rel.shape + (4,))
        cinza = QColor(self.COR_TRACIONADA)
        tracionado = (~fora & (s <= 0.0)).T
        rgba[tracionado] = (cinza.red(), cinza.green(), cinza.blue(), 255)
        rgba[fora.T, 3] = 0
        self.imagem = pg.ImageItem(rgba)
        dx = (cena.xs[1] - cena.xs[0]) * cm if len(cena.xs) > 1 else 1.0
        dy = (cena.ys[1] - cena.ys[0]) * cm if len(cena.ys) > 1 else 1.0
        self.imagem.setRect(cena.xs[0] * cm - dx / 2, cena.ys[0] * cm - dy / 2, len(cena.xs) * dx, len(cena.ys) * dy)
        self.addItem(self.imagem)
        self.barra.setLevels((0.0, pico))
        # isolinhas a 25, 50 e 75 % do pico (na grade, coordenadas da imagem)
        dados = np.where(fora, -1.0, s).T
        for f in (0.25, 0.50, 0.75):
            iso = pg.IsocurveItem(data=dados, level=f * pico, pen=pg.mkPen(255, 255, 255, 150, width=1))
            iso.setParentItem(self.imagem)
            self.isolinhas.append(iso)
        for anel in cena.contornos:
            poli = QGraphicsPolygonItem(QPolygonF([QPointF(float(x) * cm, float(y) * cm) for x, y in anel]))
            poli.setPen(pg.mkPen(CORES.texto, width=2))
            self.addItem(poli)
        ext = np.vstack(cena.contornos) * cm
        (x0, y0), (x1, y1) = ext.min(axis=0), ext.max(axis=0)
        for segs, cor, rotulo, estilo in ((cena.linha_neutra, CORES.vermelho, "LN", pg.QtCore.Qt.PenStyle.DashLine),
                                          (cena.linha_eps_c2, CORES.ambar, "εc2", pg.QtCore.Qt.PenStyle.DotLine)):
            for k, ((xa, ya), (xb, yb)) in enumerate(segs):
                self.addItem(pg.PlotDataItem([xa * cm, xb * cm], [ya * cm, yb * cm],
                                             pen=pg.mkPen(cor, width=2, style=estilo)))
                if k == 0:
                    t = pg.TextItem(rotulo, color=cor, anchor=(0.5, 1.2))
                    t.setPos((xa + xb) / 2 * cm, (ya + yb) / 2 * cm)
                    self.addItem(t)
        x_dir = x1 + 3.0
        extremas = set()
        if cena.barras and rotular_extremas:
            extremas = {min(range(len(cena.barras)), key=lambda i: cena.barras[i].sigma),
                        max(range(len(cena.barras)), key=lambda i: cena.barras[i].sigma)}
        for i, b in enumerate(cena.barras):
            cor = CORES.petroleo_escuro if b.sigma >= 0 else CORES.vermelho
            preenchimento = "#1E2B2E" if b.sigma >= 0 else CORES.vermelho      # escuro: contrasta com qualquer mapa
            self.addItem(pg.ScatterPlotItem([b.x * cm], [b.y * cm], size=b.bitola_mm / 10.0, pxMode=False,
                                            pen=pg.mkPen("w", width=2), brush=pg.mkBrush(preenchimento)))
            if i in extremas:                          # só as barras de maior e de menor tensão, sem encavalar
                t = pg.TextItem(f"σs = {_fmt(b.sigma / 1000, 0)} MPa", color=cor, anchor=(0, 0.5),
                                fill=pg.mkBrush(255, 255, 255, 210))
                t.setPos(x_dir, b.y * cm)                 # fora da seção, na altura da barra
                self.addItem(pg.PlotDataItem([b.x * cm, x_dir], [b.y * cm, b.y * cm],
                                             pen=pg.mkPen(cor, width=1, style=pg.QtCore.Qt.PenStyle.DotLine)))
                self.addItem(t)
        folga = 0.12 * max(x1 - x0, y1 - y0)
        self.setRange(xRange=(x0 - folga, x1 + folga + 0.6 * (x1 - x0)), yRange=(y0 - folga, y1 + folga),
                      padding=0)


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
