"""P.7c: o documento de desenho do projeto aberto pelo duplo clique numa vista da folha.

A janela edita uma cópia na vista do editor gráfico (`VistaDocumento`, com o desfazer dela); OK devolve a cópia e a
janela principal grava a mudança no projeto por um comando de domínio. P.7j (DOC-17): «Salvar e verificar» grava e
marca o detalhe como verificado e detalhado; o verificado mostra o cadeado (DOC-22) e a edição segue normal, com o
aviso ao salvar. P.4e2: «Ferros em 3D» abre os ferros do documento na vista 3D com o menu de avisos de colisão; a
seleção vai e volta entre as duas vistas e a proposta aceita entra como comando do documento (desfazer do editor).
P.3h: as mesmas barras de edição do editor de detalhe típico (níveis, desenho e edição, ferros, conferência), para
editar o detalhe gerado do pilar, do bloco ou da sapata com desfazer e a tabela refeita a cada mudança.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.folha.edicao_documento import EdicaoDocumento


def tipo_igualavel(doc) -> str | None:
    """O tipo do «Detalhar elementos» («blocos», «sapatas», «pilares») do detalhe que tem o botão «Igualar elementos
    similares»; None nos demais (pedido de 21/11/2026: sapatas, blocos e pilares)."""
    from estructo.aplicacoes.igualar import TIPO_DO_DETALHE
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    return TIPO_DO_DETALHE.get(a.get("tipo"))


class JanelaDocumentoProjeto(EdicaoDocumento, QDialog):
    TITULO_CONFIRMAR = "Detalhe do elemento"

    def __init__(self, doc, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaDocumentoProjeto")
        self.setWindowTitle(f"{doc.nome} — documento do projeto")
        self.resize(1280, 800)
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
        self.vista.setObjectName("vistaDocumentoProjeto")
        self.montar_edicao(coluna, QHBoxLayout())                     # P.3h: níveis, ferramentas, ferros, conferência
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.verificar_pedido = False
        self.botao_verificar = QPushButton("Salvar e verificar")
        self.botao_verificar.setObjectName("verificarDetalhe")
        self.botao_verificar.setToolTip("Grava e marca o detalhe como verificado e detalhado (cadeado na miniatura)")
        self.botao_verificar.setEnabled(estado != "Verificada")
        botoes.addButton(self.botao_verificar, QDialogButtonBox.ButtonRole.ActionRole)
        self.botao_3d = QPushButton("Ferros em 3D")
        self.botao_3d.setObjectName("ferrosEm3d")
        self.botao_3d.setToolTip("Mostra os ferros do desenho em 3D, com os avisos de colisão e a seleção ligada")
        self.botao_3d.clicked.connect(self.abrir_3d)
        botoes.addButton(self.botao_3d, QDialogButtonBox.ButtonRole.ActionRole)
        # Eng. Rodrigo, 21/11/2026: por padrão nada é igualado; o botão junta os blocos, sapatas ou pilares com a mesma
        # geometria e armação (até 5 por grupo) e os igualados ganham a tarja «Elemento IGUALADO»
        self.igualar_pedido = False
        self.botao_igualar = QPushButton("Igualar elementos similares")
        self.botao_igualar.setObjectName("igualarSimilares")
        self.botao_igualar.setToolTip("Iguala os elementos deste tipo com a mesma geometria e a mesma armação (até 5 "
                                      "por detalhe); os igualados ficam com a tarja «Elemento IGUALADO»")
        self.botao_igualar.setVisible(tipo_igualavel(doc) is not None)
        self.botao_igualar.clicked.connect(self.igualar_similares)
        botoes.addButton(self.botao_igualar, QDialogButtonBox.ButtonRole.ActionRole)
        self.janela_3d = None
        self.vista.selecaoMudou.connect(self._selecao_para_3d)        # uma ligação só, viva com a janela 3D ou não
        self.vista.documentoMudou.connect(self._documento_mudou_3d)
        self.botao_verificar.clicked.connect(self.salvar_e_verificar)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self._listar_niveis()
        self._conferir()

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        """O detalhe abre enquadrado (fatia da viga, 17/11/2026: antes abria pequeno no meio da área)."""
        super().showEvent(evento)
        if not getattr(self, "_enquadrado", False):
            self._enquadrado = True
            QTimer.singleShot(0, self.vista.enquadrar)

    def documento(self):
        return self.vista.doc

    def alterado(self) -> bool:
        return self.campos_alterados() != {}

    def campos_alterados(self) -> dict:
        """P.3h: o que a edição mudou no documento (objetos e níveis), para o comando de domínio da janela principal."""
        return {c: getattr(self.vista.doc, c) for c in ("objetos", "niveis")
                if getattr(self.vista.doc, c) != getattr(self.original, c)}

    def reject(self) -> None:
        """Cancelar com edição feita pergunta antes de descartar (P.3h: a janela agora edita de verdade)."""
        if self.alterado() and not self.confirmar("Descartar as mudanças feitas no detalhe?"):
            return
        super().reject()

    def salvar_e_verificar(self) -> None:
        self.verificar_pedido = True
        self.accept()

    def igualar_similares(self) -> None:
        """Grava o que foi editado e pede à janela principal a igualação (comando de domínio, com desfazer)."""
        self.igualar_pedido = True
        self.accept()

    # --- P.4e2: ferros em 3D ----------------------------------------------------------------------------------------
    def abrir_3d(self):
        """P.4e3: as barras vêm da colocação da aplicação que gerou o documento (sapata...), ligadas ao 2D pela marca;
        sem aplicação, os ferros no plano do desenho, um a um."""
        from estructo.colisao import colocacao as co
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        if self.janela_3d is not None and self.janela_3d.isVisible():
            self.janela_3d.raise_()
            return self.janela_3d
        try:
            self.colocacao = co.do_documento(self.vista.doc)
        except ValueError as erro:
            self.vista.comandoRecusado.emit(f"Ferros em 3D: {erro}")
            return None
        c = self.colocacao
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=self.vista.doc.nome,
                              aplicar=self._aplicar_proposta, contatos=c.contatos)
        if not c.editavel:
            j.motivo_sem_aceitar = (f"O desenho é da aplicação ({c.origem}) e é refeito pelos dados dela: corrija nos "
                                    "dados da aplicação")
            j._preencher()
        j.barrasSelecionadas.connect(lambda ids: self.vista.selecionar(self.colocacao.objetos_de(ids)))
        j.destroyed.connect(lambda *_a, j=j: self._janela_3d_fechada() if self.janela_3d is j else None)
        j.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.janela_3d = j
        j.show()
        self._selecao_para_3d(list(self.vista.selecionados))
        return j

    def _janela_3d_fechada(self, *_):
        self.janela_3d = None

    def _selecao_para_3d(self, ids):
        if self.janela_3d is not None and self.janela_3d.isVisible():
            self.janela_3d.selecionar_barras(self.colocacao.barras_de(ids))

    def _documento_mudou_3d(self):
        if self.janela_3d is not None and self.janela_3d.isVisible():
            from estructo.colisao import colocacao as co
            try:
                self.colocacao = co.do_documento(self.vista.doc)
            except ValueError:
                return
            c = self.colocacao
            self.janela_3d.recarregar(c.barras, c.hospedeiros, c.contatos)

    def _aplicar_proposta(self, proposta) -> None:
        from estructo.colisao import cena as cn
        from estructo.desenho import comandos_documento as cd
        try:
            if not self.colocacao.editavel:
                raise cd.ComandoRecusado(f"o desenho é da aplicação ({self.colocacao.origem}) e é refeito pelos dados "
                                         "dela; corrija nos dados da aplicação")
            dif = cn.diferenca_no_documento(self.vista.doc, self.colocacao.plano, proposta)
        except cd.ComandoRecusado as erro:
            self.vista.comandoRecusado.emit(str(erro))
            if self.janela_3d is not None:
                self.janela_3d.proposta.setText(f"Recusado: {erro}")
            return
        self.vista.executar(dif)

    def done(self, r) -> None:
        if self.janela_3d is not None:
            self.janela_3d.close()
        super().done(r)
