"""Q.8b7: janela do «Por quê?» de uma barra da treliça do bloco: a árvore de `por_que.explicar`, aberta por inteiro,
com «Copiar» (texto indentado, para o memorial ou um e-mail)."""
from __future__ import annotations

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QPushButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from estructo.fundacoes.blocos import por_que as pq


class DialogoPorQue(QDialog):
    def __init__(self, arvore: pq.Item, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Por quê? — {arvore.titulo}")
        self.arvore = arvore
        self.lista = QTreeWidget()
        self.lista.setObjectName("arvorePorQue")
        self.lista.setColumnCount(2)
        self.lista.setHeaderLabels(["Passo", "Valor"])
        self.lista.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.lista.header().setStretchLastSection(True)
        self.lista.addTopLevelItem(self._item(arvore))
        self.lista.expandAll()
        self.botao_copiar = QPushButton("Copiar")
        self.botao_copiar.setToolTip("Copia a explicação em texto, com a indentação dos passos")
        self.botao_copiar.clicked.connect(self.copiar)
        fechar = QPushButton("Fechar")
        botoes = QDialogButtonBox()
        botoes.addButton(self.botao_copiar, QDialogButtonBox.ButtonRole.ActionRole)
        botoes.addButton(fechar, QDialogButtonBox.ButtonRole.RejectRole)
        botoes.rejected.connect(self.reject)
        coluna = QVBoxLayout(self)
        coluna.addWidget(self.lista, 1)
        coluna.addWidget(botoes)
        self.resize(900, 620)

    def _item(self, no: pq.Item) -> QTreeWidgetItem:
        it = QTreeWidgetItem([no.titulo, no.valor])
        it.setToolTip(0, no.titulo)                      # texto inteiro quando a coluna corta
        it.setToolTip(1, no.valor)
        for f in no.filhos:
            it.addChild(self._item(f))
        return it

    def copiar(self) -> str:
        txt = pq.texto(self.arvore)
        QGuiApplication.clipboard().setText(txt)
        return txt
