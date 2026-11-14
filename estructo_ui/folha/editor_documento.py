"""P.7c: o documento de desenho do projeto aberto pelo duplo clique numa vista da folha.

A janela edita uma cópia na vista do editor gráfico (`VistaDocumento`, com o desfazer dela); OK devolve a cópia e a
janela principal grava a mudança no projeto por um comando de domínio. P.7j (DOC-17): «Salvar e verificar» grava e
marca o detalhe como verificado e detalhado; o verificado mostra o cadeado (DOC-22) e a edição segue normal, com o
aviso ao salvar.
"""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QPushButton, QVBoxLayout

from estructo_ui.desenho2d.documento_vista import VistaDocumento


class JanelaDocumentoProjeto(QDialog):
    def __init__(self, doc, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaDocumentoProjeto")
        self.setWindowTitle(f"{doc.nome} — documento do projeto")
        self.resize(1000, 680)
        self.original = doc
        coluna = QVBoxLayout(self)
        estado = getattr(doc, "verificacao", "Gerada")
        cadeado = "🔒 " if estado == "Verificada" else ""
        self.estado = QLabel(f"{cadeado}{doc.nome}, escala 1:{doc.escala} • {estado}. As folhas que mostram este "
                             f"documento mudam junto ao gravar.")
        self.estado.setObjectName("estadoVerificacao")
        if estado == "Verificada":
            self.estado.setStyleSheet("color:#2E7D32; font-weight:600;")
        coluna.addWidget(self.estado)
        self.vista = VistaDocumento(copy.deepcopy(doc))
        coluna.addWidget(self.vista, 1)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.verificar_pedido = False
        self.botao_verificar = QPushButton("Salvar e verificar")
        self.botao_verificar.setObjectName("verificarDetalhe")
        self.botao_verificar.setToolTip("Grava e marca o detalhe como verificado e detalhado (cadeado na miniatura)")
        self.botao_verificar.setEnabled(estado != "Verificada")
        botoes.addButton(self.botao_verificar, QDialogButtonBox.ButtonRole.ActionRole)
        self.botao_verificar.clicked.connect(self.salvar_e_verificar)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def documento(self):
        return self.vista.doc

    def alterado(self) -> bool:
        return self.vista.doc.objetos != self.original.objetos

    def salvar_e_verificar(self) -> None:
        self.verificar_pedido = True
        self.accept()
