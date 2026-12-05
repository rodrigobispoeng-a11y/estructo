"""Título da planta (G.18, pedido do Eng. Rodrigo de 05/12/2026): o texto e a opção «Em todos os pavimentos» (o mesmo
título, na mesma posição, em todas as plantas; cada um apagável à parte). Os campos {PAVIMENTO}, {pavimento}, {nivel} e
{escala} saem com os dados de cada planta (`estructo/modelo/titulos_planta.py`)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
)

DICA_CAMPOS = ("Campos: {PAVIMENTO} nome em maiúsculas, {pavimento} nome como digitado, {nivel} cota do piso, "
               "{escala} escala da vista.")


class JanelaTituloReplicado(QDialog):
    def __init__(self, titulo: str, texto: str = "", em_todos: bool = True, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaTituloReplicado")
        self.setWindowTitle(titulo)
        corpo = QVBoxLayout(self)
        corpo.addWidget(QLabel("Texto:"))
        self.texto = QPlainTextEdit(texto)
        self.texto.setObjectName("textoTitulo")
        self.texto.setFixedHeight(64)
        corpo.addWidget(self.texto)
        dica = QLabel(DICA_CAMPOS)
        dica.setWordWrap(True)
        dica.setObjectName("dicaCampos")
        corpo.addWidget(dica)
        self.em_todos = QCheckBox("Em todos os pavimentos")
        self.em_todos.setObjectName("emTodosPavimentos")
        self.em_todos.setToolTip("O mesmo título, na mesma posição, em todas as plantas; apagar numa planta não mexe "
                                 "nas outras")
        self.em_todos.setChecked(em_todos)
        corpo.addWidget(self.em_todos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        corpo.addWidget(botoes)
        self.setMinimumWidth(460)

    def resposta(self) -> tuple[str, bool] | None:
        texto = self.texto.toPlainText()
        return (texto, self.em_todos.isChecked()) if texto.strip() else None
