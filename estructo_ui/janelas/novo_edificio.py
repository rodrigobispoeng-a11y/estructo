"""Primeira ação de Novo edifício (pedido do Eng. Rodrigo, 07/11/2026), como o Novo projeto do
Revit: escolher o template de partida (ou nenhum) e se cria um edifício ou um template de edifício.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QGroupBox, QHBoxLayout, QPushButton, QRadioButton,
    QVBoxLayout, QWidget,
)

from estructo.modelo.template_edificio import EXTENSAO

NENHUM = "Nenhum (padrões do projeto)"


def templates_disponiveis(pasta: str, recentes: list[str]) -> list[str]:
    """Templates da pasta de bibliotecas e os usados recentemente, sem repetição, que existem."""
    vistos: list[str] = []
    candidatos = list(recentes)
    if pasta and Path(pasta).is_dir():
        candidatos += sorted(str(p) for p in Path(pasta).glob(f"*{EXTENSAO}"))
    for c in candidatos:
        if c and c not in vistos and Path(c).is_file():
            vistos.append(c)
    return vistos


class DialogoNovoEdificio(QDialog):
    def __init__(self, pasta: str = "", recentes: list[str] | None = None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoNovoEdificio")
        self.setWindowTitle("Novo edifício")
        self.pasta = pasta
        coluna = QVBoxLayout(self)

        grupo = QGroupBox("Template de edifício")
        linha = QHBoxLayout(grupo)
        self.template = QComboBox()
        self.template.setObjectName("templateNovoEdificio")
        self.template.setMinimumWidth(320)
        self.template.addItem(NENHUM, None)
        for caminho in templates_disponiveis(pasta, recentes or []):
            self.template.addItem(Path(caminho).stem, caminho)
            self.template.setItemData(self.template.count() - 1, caminho, 3)   # dica com o caminho
        self.botao_procurar = QPushButton("Procurar…")
        self.botao_procurar.clicked.connect(lambda: self.procurar())
        linha.addWidget(self.template, 1)
        linha.addWidget(self.botao_procurar)
        coluna.addWidget(grupo)

        grupo_criar = QGroupBox("Criar novo")
        linha_criar = QHBoxLayout(grupo_criar)
        self.opcao_edificio = QRadioButton("Edifício")
        self.opcao_template = QRadioButton("Template de edifício")
        self.opcao_edificio.setChecked(True)
        linha_criar.addWidget(self.opcao_edificio)
        linha_criar.addWidget(self.opcao_template)
        linha_criar.addStretch(1)
        coluna.addWidget(grupo_criar)

        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def procurar(self, caminho: str | None = None) -> bool:
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(self, "Escolher template de edifício", self.pasta,
                                                     f"Template de edifício (*{EXTENSAO})")
            if not caminho:
                return False
        indice = self.template.findData(caminho)
        if indice < 0:
            self.template.addItem(Path(caminho).stem, caminho)
            indice = self.template.count() - 1
        self.template.setCurrentIndex(indice)
        return True

    def template_escolhido(self) -> str | None:
        return self.template.currentData()

    def criar_template(self) -> bool:
        return self.opcao_template.isChecked()
