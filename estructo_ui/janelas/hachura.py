"""Hachura de desenho (pedido do Eng. Rodrigo, 11/11/2026 19h27): padrão, cor e transparência da hachura que o usuário
desenha por polígono fechado ou retângulo, só no modo fôrmas (Ctrl+P)."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QFormLayout, QHBoxLayout, QPushButton, QSlider, QLabel, QVBoxLayout, QWidget,
)
from PySide6.QtCore import Qt

from estructo.modelo.elementos import PADROES_HACHURA
from estructo_ui.entrada import BarraAplicarCancelar


class JanelaHachura(QDialog):
    def __init__(self, padrao: str = "Diagonal", cor: str = "", opacidade: float = 1.0,
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaHachura")
        self.setWindowTitle("Hachura")
        coluna = QVBoxLayout(self)
        forma = QFormLayout()
        self.padrao = QComboBox()
        self.padrao.setObjectName("padraoHachura")
        self.padrao.addItems(PADROES_HACHURA)
        self.padrao.setCurrentText(padrao if padrao in PADROES_HACHURA else "Diagonal")
        forma.addRow("Padrão", self.padrao)
        self._cor = cor
        self.botao_cor = QPushButton()
        self.botao_cor.setObjectName("corHachura")
        self.botao_cor.clicked.connect(self._escolher_cor)
        da_layer = QPushButton("Da layer")
        da_layer.clicked.connect(lambda: self.definir_cor(""))
        linha = QHBoxLayout()
        linha.addWidget(self.botao_cor, 1)
        linha.addWidget(da_layer)
        forma.addRow("Cor", linha)
        self.transparencia = QSlider(Qt.Orientation.Horizontal)
        self.transparencia.setObjectName("transparenciaHachura")
        self.transparencia.setRange(0, 100)
        self.transparencia.setValue(round((1.0 - opacidade) * 100))
        self.rotulo_transparencia = QLabel()
        self.transparencia.valueChanged.connect(lambda v: self.rotulo_transparencia.setText(f"{v} %"))
        linha_t = QHBoxLayout()
        linha_t.addWidget(self.transparencia, 1)
        linha_t.addWidget(self.rotulo_transparencia)
        forma.addRow("Transparência", linha_t)
        coluna.addLayout(forma)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self.rotulo_transparencia.setText(f"{self.transparencia.value()} %")
        self.definir_cor(cor)

    def definir_cor(self, cor: str) -> None:
        self._cor = cor
        self.botao_cor.setText(cor.upper() if cor else "Da layer")
        if cor:
            claro = QColor(cor).lightness() > 128
            self.botao_cor.setStyleSheet(f"background:{cor}; color:{'#000000' if claro else '#FFFFFF'};")
        else:
            self.botao_cor.setStyleSheet("")

    def _escolher_cor(self) -> None:
        cor = QColorDialog.getColor(QColor(self._cor or "#808080"), self, "Cor da hachura")
        if cor.isValid():
            self.definir_cor(cor.name().upper())

    def valores(self) -> tuple[str, str, float]:
        """(padrão, cor "#RRGGBB" ou "" = a da layer, opacidade de 0 a 1)."""
        return self.padrao.currentText(), self._cor, round(1.0 - self.transparencia.value() / 100.0, 4)
