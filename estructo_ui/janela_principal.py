"""Janela principal do Estructo. Por enquanto vazia; o shell Conceito A entra na Fase B."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMainWindow

import estructo

TITULO = "ESTRUCTO"


class JanelaPrincipal(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{TITULO} {estructo.__version__}")
        self.resize(1366, 768)
        aviso = QLabel("Estructo em construção. Interface Conceito A nas próximas etapas.")
        aviso.setObjectName("avisoConstrucao")
        self.setCentralWidget(aviso)
