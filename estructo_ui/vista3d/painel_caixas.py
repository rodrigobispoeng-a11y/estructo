"""Painel «Caixas de corte» da janela 3D (pedido do Eng. Rodrigo de 28/11/2026: «caixas de cortes na vista 3D, de
forma livre»).

Cada caixa salva aparece com o nome e a marca «na prancha» (a caixa de seleção do item: a região dela vira detalhe
ampliado na folha «Perspectivas da estrutura»). O clique liga a caixa na vista, com o manipulador para editar; dois
cliques renomeiam. A barra cria uma caixa livre (2 cliques no modelo, salva com o próximo nome), salva o corte atual,
atualiza a escolhida com o corte atual, renomeia e exclui (com confirmação).
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFrame, QLabel, QListWidgetItem, QToolBar, QVBoxLayout

from estructo_ui.tema.qt import icone
from estructo_ui.vista3d.lista_com_marca import ListaComMarca


class PainelCaixas(QFrame):
    ID = Qt.ItemDataRole.UserRole

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.setObjectName("tc_painel_caixas")
        self._ref_janela = weakref.ref(janela)
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 6, 6)
        titulo = QLabel("Caixas de corte")
        titulo.setObjectName("tc_titulo_painel")
        col.addWidget(titulo)
        sub = QLabel("Caixas salvas deste edifício. Marcada: vai como detalhe para a folha de perspectivas")
        sub.setObjectName("tc_subtitulo_painel")
        sub.setWordWrap(True)
        col.addWidget(sub)
        self.ferramentas = QToolBar()
        self.ferramentas.setObjectName("tc_ferramentas_caixas")
        self.ferramentas.setIconSize(QSize(18, 18))
        self.acoes: dict[str, QAction] = {}
        for chave, nome_icone, rotulo, dica, funcao in (
                ("nova", "caixa_corte", "Nova caixa livre", "Clique em dois cantos opostos no modelo; a caixa nasce "
                 "com o próximo nome e gira no manipulador", lambda: self.janela.nova_caixa_livre()),
                ("salvar", "vista_salvar", "Salvar caixa atual", "Salva a caixa de corte ligada na vista com um nome "
                 "novo", lambda: self.janela.salvar_caixa()),
                ("atualizar", "vista_atualizar", "Atualizar com a caixa atual", "A caixa escolhida passa a ser a "
                 "ligada na vista, mantendo o nome", lambda: self._no_escolhido(self.janela.atualizar_caixa)),
                ("renomear", "renomear_ifc", "Renomear", "Troca o nome da caixa escolhida (dois cliques também)",
                 lambda: self._no_escolhido(self.janela.pedir_renomear_caixa)),
                ("excluir", "apagar", "Excluir", "Exclui a caixa escolhida (pede confirmação)",
                 lambda: self._no_escolhido(self.janela.pedir_excluir_caixa))):
            a = self.ferramentas.addAction(icone(nome_icone), rotulo)
            a.setObjectName(f"tc_caixa_{chave}")
            a.setToolTip(f"{rotulo}: {dica}")
            a.triggered.connect(funcao)
            self.acoes[chave] = a
        col.addWidget(self.ferramentas)
        self.lista = ListaComMarca()
        self.lista.setObjectName("tc_lista_caixas")
        self.lista.setFrameShape(QFrame.Shape.NoFrame)
        self.lista.linhaClicada.connect(lambda item: self.janela.ligar_caixa(item.data(self.ID)))
        self.lista.linhaDuploClicada.connect(lambda item: self.janela.pedir_renomear_caixa(item.data(self.ID)))
        self.lista.itemChanged.connect(self._marca_mudou)
        self.lista.currentItemChanged.connect(lambda *_: self._atualizar_botoes())
        col.addWidget(self.lista, 1)
        self.vazio = QLabel("Nenhuma caixa salva. Use «Nova caixa livre» ou ligue uma caixa de corte e clique em "
                            "«Salvar caixa atual».")
        self.vazio.setObjectName("tc_subtitulo_painel")
        self.vazio.setWordWrap(True)
        col.addWidget(self.vazio)
        self.montar()

    @property
    def janela(self):
        return self._ref_janela()

    def escolhido(self) -> str | None:
        item = self.lista.currentItem()
        return item.data(self.ID) if item is not None else None

    def _no_escolhido(self, funcao) -> None:
        if self.escolhido():
            funcao(self.escolhido())

    def _marca_mudou(self, item) -> None:
        self.janela.marcar_na_prancha(item.data(self.ID), item.checkState() == Qt.CheckState.Checked)

    def _atualizar_botoes(self) -> None:
        tem = self.escolhido() is not None
        for chave in ("atualizar", "renomear", "excluir"):
            self.acoes[chave].setEnabled(tem)

    def montar(self, escolher: str | None = None) -> None:
        escolher = escolher or self.escolhido()
        self.lista.blockSignals(True)
        self.lista.clear()
        for c in self.janela.caixas_corte:
            livre = " (livre)" if c.corte.get("eixos") else ""
            item = QListWidgetItem(icone("caixa_corte"), f"{c.nome}{livre}")
            item.setData(self.ID, c.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if c.na_prancha else Qt.CheckState.Unchecked)
            item.setToolTip(f"{c.nome}\nClique: liga a caixa na vista. Dois cliques: renomear. Marcada: vai para a "
                            "folha de perspectivas")
            self.lista.addItem(item)
            if c.id == escolher:
                self.lista.setCurrentItem(item)
        self.lista.blockSignals(False)
        self.vazio.setVisible(not self.janela.caixas_corte)
        self._atualizar_botoes()
