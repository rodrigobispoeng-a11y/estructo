"""Peças pequenas de tela usadas pela janela principal e pelas janelas de entrada."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from estructo_ui.tema.qt import icone


def faixa_aviso(texto: str, tipo: str = "ambar", nome_icone: str = "aviso") -> QFrame:
    quadro = QFrame()
    quadro.setProperty("aviso", tipo)
    linha = QHBoxLayout(quadro)
    linha.setContentsMargins(8, 4, 8, 4)
    simbolo = QLabel()
    simbolo.setPixmap(icone(nome_icone).pixmap(16, 16))
    linha.addWidget(simbolo)
    linha.addWidget(QLabel(texto), 1)
    return quadro
