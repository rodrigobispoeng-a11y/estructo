"""P.7c: o documento de desenho do projeto aberto pelo duplo clique numa vista da folha.

A janela edita uma cópia na vista do editor gráfico (`VistaDocumento`, com o desfazer dela); OK devolve a cópia e a
janela principal grava a mudança no projeto por um comando de domínio. O editor completo de cada aplicação (sapata,
viga alavanca…) com o botão Verificar é a P.7j.
"""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout

from estructo_ui.desenho2d.documento_vista import VistaDocumento


class JanelaDocumentoProjeto(QDialog):
    def __init__(self, doc, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaDocumentoProjeto")
        self.setWindowTitle(f"{doc.nome} — documento do projeto")
        self.resize(1000, 680)
        self.original = doc
        coluna = QVBoxLayout(self)
        coluna.addWidget(QLabel(f"{doc.nome}, escala 1:{doc.escala}. As folhas que mostram este documento mudam "
                                f"junto ao gravar."))
        self.vista = VistaDocumento(copy.deepcopy(doc))
        coluna.addWidget(self.vista, 1)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def documento(self):
        return self.vista.doc

    def alterado(self) -> bool:
        return self.vista.doc.objetos != self.original.objetos
