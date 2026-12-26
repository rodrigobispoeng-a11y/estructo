"""Renumerar os ferros com prévia (P.3f): a lista dos ferros que mudam de marca ("N5 → N1"), todos marcados de início;
o usuário desmarca os que ficam. O comando é `comandos_documento.renumerar_ferros`, com desfazer."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QVBoxLayout


class JanelaRenumerarFerros(QDialog):
    """`proposta`: lista de `Renumeracao` (id, atual, nova); `descricoes`: id → texto curto do ferro."""

    def __init__(self, proposta, descricoes: dict, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Renumerar ferros")
        self.setObjectName("janelaRenumerarFerros")
        self.resize(460, 360)
        coluna = QVBoxLayout(self)
        mudam = [p for p in proposta if p.atual != p.nova]
        rotulo = QLabel(f"{len(mudam)} de {len(proposta)} ferro(s) mudam de marca. Ferros iguais (aço, bitola, "
                        f"comprimento e forma) ficam com a mesma marca, na ordem do desenho. Ctrl+Z volta.")
        rotulo.setWordWrap(True)
        coluna.addWidget(rotulo)
        self.lista = QListWidget()
        self.lista.setObjectName("listaRenumeracao")
        for p in mudam:
            item = QListWidgetItem(f"N{p.atual} → N{p.nova}   {descricoes.get(p.id, '')}")
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.lista.addItem(item)
        coluna.addWidget(self.lista, 1)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Renumerar os marcados")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def escolhidos(self) -> list[str]:
        return [self.lista.item(k).data(Qt.ItemDataRole.UserRole) for k in range(self.lista.count())
                if self.lista.item(k).checkState() == Qt.CheckState.Checked]
