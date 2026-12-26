"""P.12b9: a sondagem (camadas e SPT) das calculadoras, para a entrada do FundaCalc (`fundacoes.estacas.calculadora`).

As mesmas tabelas da calculadora de estaca (P.12c-estaca): camadas (topo, base, solo do FundaCalc) e o N de cada metro.
Profundidades em m; a tela não calcula, só lê as células. `mudou` sai a cada edição.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.estacas import calculadora as ce


class TabelaSondagem(QWidget):
    mudou = Signal()

    def __init__(self, camadas, spt, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.camadas = QTableWidget(0, 3)
        self.camadas.setObjectName("tabelaCamadasSondagem")
        self.camadas.setHorizontalHeaderLabels(("Topo (m)", "Base (m)", "Solo"))
        self.spt = QTableWidget(0, 2)
        self.spt.setObjectName("tabelaSPT")
        self.spt.setHorizontalHeaderLabels(("Profundidade (m)", "NSPT"))
        for t, altura in ((self.camadas, 110), (self.spt, 180)):
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            t.verticalHeader().setVisible(False)
            t.setMinimumHeight(altura)
        for c in camadas:
            self._linha_camada(c)
        for z, n in spt:
            self._linha_spt(z, n)
        self.camadas.itemChanged.connect(lambda *_: self.mudou.emit())
        self.spt.itemChanged.connect(lambda *_: self.mudou.emit())
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(QLabel("Camadas (profundidades na sondagem)"))
        col.addWidget(self.camadas)
        col.addWidget(self._botoes(lambda: self._linha_camada(None), self.camadas))
        col.addWidget(QLabel("SPT (N de cada metro, o trecho acima da leitura)"))
        col.addWidget(self.spt)
        col.addWidget(self._botoes(lambda: self._linha_spt(None, 10.0), self.spt))

    def _botoes(self, mais, tabela) -> QWidget:
        w = QWidget()
        lb = QHBoxLayout(w)
        lb.setContentsMargins(0, 0, 0, 0)
        b_mais, b_menos = QPushButton("+ linha"), QPushButton("− linha")
        b_mais.clicked.connect(lambda *_: (mais(), self.mudou.emit()))
        b_menos.clicked.connect(lambda *_: self._tirar(tabela))
        lb.addWidget(b_mais)
        lb.addWidget(b_menos)
        lb.addStretch(1)
        return w

    def _linha_camada(self, c) -> None:
        i = self.camadas.rowCount()
        if c is None:
            base = self._valor(self.camadas, i - 1, 1) if i else 0.0
            c = ce.CamadaSolo(base, base + 3.0)
        self.camadas.blockSignals(True)
        self.camadas.insertRow(i)
        self.camadas.setItem(i, 0, QTableWidgetItem(un.formatar_numero(c.topo, 2)))
        self.camadas.setItem(i, 1, QTableWidgetItem(un.formatar_numero(c.base, 2)))
        solo = QComboBox()
        solo.addItems(ce.SOLOS)
        solo.setCurrentText(c.solo)
        solo.currentIndexChanged.connect(lambda *_: self.mudou.emit())
        self.camadas.setCellWidget(i, 2, solo)
        self.camadas.blockSignals(False)

    def _linha_spt(self, z, n) -> None:
        i = self.spt.rowCount()
        if z is None:
            z = (self._valor(self.spt, i - 1, 0) if i else 0.0) + 1.0
        self.spt.blockSignals(True)
        self.spt.insertRow(i)
        self.spt.setItem(i, 0, QTableWidgetItem(un.formatar_numero(z, 2)))
        self.spt.setItem(i, 1, QTableWidgetItem(un.formatar_numero(n, 0)))
        self.spt.blockSignals(False)

    def _tirar(self, tabela: QTableWidget) -> None:
        if tabela.rowCount() > 1:
            tabela.removeRow(tabela.rowCount() - 1)
            self.mudou.emit()

    @staticmethod
    def _valor(tabela: QTableWidget, i: int, j: int) -> float:
        item = tabela.item(i, j)
        try:
            return un.ler_numero((item.text() if item else "").strip())
        except ValueError as erro:
            raise ValueError(f"sondagem, linha {i + 1}, coluna «{tabela.horizontalHeaderItem(j).text()}»: "
                             f"{erro}") from erro

    def dados(self) -> tuple[list, list]:
        """(camadas `CamadaSolo`, leituras (z, N)). ValueError com a célula que não é número."""
        camadas = [ce.CamadaSolo(self._valor(self.camadas, i, 0), self._valor(self.camadas, i, 1),
                                 self.camadas.cellWidget(i, 2).currentText()) for i in range(self.camadas.rowCount())]
        spt = [(self._valor(self.spt, i, 0), self._valor(self.spt, i, 1)) for i in range(self.spt.rowCount())]
        return camadas, spt
