"""Hachura de desenho (pedido do Eng. Rodrigo, 11/11/2026 19h27): padrão, cor e transparência da hachura que o usuário
desenha por polígono fechado ou retângulo, só no modo fôrmas (Ctrl+P).

22/11/2026 20h49: os padrões são os do CAD (`estructo.desenho.padroes_hachura`), com a amostra de cada um na lista."""
from __future__ import annotations

from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QFormLayout, QHBoxLayout, QPushButton, QSlider, QLabel, QVBoxLayout, QWidget,
)
from PySide6.QtCore import QLineF, QSize, Qt

from estructo.desenho import padroes_hachura as ph
from estructo.modelo.elementos import PADROES_HACHURA
from estructo_ui.entrada import BarraAplicarCancelar


AMOSTRA_PX = (60, 24)
AMOSTRA_MM = (24.0, 9.6)                # a amostra mostra o padrão como sai no papel, 2,5 px por mm


def amostra(nome: str) -> QIcon:
    """Ícone com o padrão em tamanho de papel (escala 1:1000 com o modelo em m = mm de papel)."""
    w, h = AMOSTRA_PX
    k = w / AMOSTRA_MM[0]
    imagem = QPixmap(w, h)
    imagem.fill(QColor("#FFFFFF"))
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setPen(QPen(QColor("#000000"), 1.0))
    cantos = [(0.0, 0.0), (AMOSTRA_MM[0] / 1000, 0.0), (AMOSTRA_MM[0] / 1000, AMOSTRA_MM[1] / 1000),
              (0.0, AMOSTRA_MM[1] / 1000)]
    if nome == "Sólida":
        pintor.fillRect(0, 0, w, h, QColor("#000000"))
    for (ax, ay), (bx, by) in ph.segmentos(cantos, nome, 1.0):
        pintor.drawLine(QLineF(ax * 1000 * k, h - ay * 1000 * k, bx * 1000 * k, h - by * 1000 * k))
    pintor.setPen(QPen(QColor("#808080"), 1.0))
    pintor.drawRect(0, 0, w - 1, h - 1)
    pintor.end()
    return QIcon(imagem)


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
        self.padrao.setIconSize(QSize(*AMOSTRA_PX))
        for nome in ph.ORDEM:
            if nome in PADROES_HACHURA:
                self.padrao.addItem(amostra(nome), ph.rotulo(nome), nome)
        k = self.padrao.findData(padrao if padrao in PADROES_HACHURA else "Diagonal")
        self.padrao.setCurrentIndex(max(k, 0))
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
        return self.padrao.currentData(), self._cor, round(1.0 - self.transparencia.value() / 100.0, 4)
