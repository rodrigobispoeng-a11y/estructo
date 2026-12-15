"""Janela dos estilos de plotagem (pedidos do Eng. Rodrigo de 21/11/2026 23h40–23h41).

À esquerda, os estilos: os do programa (planta de fôrmas, locação de pilares, locação de estacas, corte), que não se
alteram, e os salvos pelo usuário. À direita, o que o estilo escolhido muda em cada parte, sobre o estado fôrmas do
esquema de plotagem: se aparece e o estilo da linha («Do esquema» = sem mudança). Embaixo, o estilo de cada categoria
de pavimento (dados do edifício). 22/11/2026 00h28: também o padrão e a cor da hachura de preenchimento: a planta recebe sozinha o estilo da categoria. «Salvar como…» grava o estilo da
tabela com um nome novo; «Aplicar nesta planta» troca o estilo só da planta aberta."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from estructo.desenho import esquema_plotagem as ep
from estructo.desenho import estilos_plotagem as es
from estructo.modelo import TIPOS_PAVIMENTO

DO_ESQUEMA = "Do esquema"
COLUNAS = ("Objeto", "Parte", "Visível", "Linha", "Hachura", "Cor da hachura")


class SubstituirEstilosPlotagem(QUndoCommand):
    """Troca os estilos de plotagem do edifício (pilha das configurações, como o esquema de plotagem)."""

    def __init__(self, projeto, edificio, dados: dict) -> None:
        super().__init__(f"Estilos de plotagem de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.estilos_plotagem or {}), copy.deepcopy(dados)

    def _aplicar(self, valor: dict) -> None:
        self.edificio.estilos_plotagem = copy.deepcopy(valor)
        if hasattr(self.projeto, "registrar_alteracao"):
            self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaEstilosPlotagem(QDialog):
    def __init__(self, dados: dict | None, estilo_da_planta: str = es.FORMAS, pai: QWidget | None = None,
                 perguntar_nome=None, esquema: ep.Esquema | None = None) -> None:
        super().__init__(pai)
        self._esquema = esquema or ep.padrao()          # o «Visível» parte do que o esquema mostra nas fôrmas
        self.setObjectName("janelaEstilosPlotagem")
        self.setWindowTitle("Estilos de plotagem")
        self.resize(860, 640)
        self._original = copy.deepcopy(dados or {})
        self._dados = copy.deepcopy(self._original)
        self.aplicar_na_planta: str | None = None          # o que a janela pediu para a planta aberta
        self._mostrado: str | None = None                   # o estilo que a tabela mostra (para guardar a edição)
        # gancho dos testes: (título, rótulo, texto) → (nome, ok)
        self._perguntar_nome = perguntar_nome or (lambda t, r, x: QInputDialog.getText(self, t, r, text=x))
        coluna = QVBoxLayout(self)
        aviso = QLabel("O estilo muda, sobre o esquema de plotagem (Ctrl+P), o que aparece, o estilo da linha e a "
                       "hachura de preenchimento de cada parte (cor 0 = sem hachura). Os estilos do programa não se alteram: use «Salvar como…» para criar o seu.")
        aviso.setWordWrap(True)
        coluna.addWidget(aviso)
        meio = QHBoxLayout()
        esquerda = QVBoxLayout()
        self.lista = QListWidget()
        self.lista.setObjectName("estilosLista")
        self.lista.currentRowChanged.connect(lambda _r: self._montar_tabela())
        esquerda.addWidget(self.lista, 1)
        self.botao_salvar = QPushButton("Salvar como…")
        self.botao_apagar = QPushButton("Apagar")
        self.botao_aplicar = QPushButton("Aplicar nesta planta")
        self.botao_salvar.clicked.connect(self.salvar_como)
        self.botao_apagar.clicked.connect(self.apagar)
        self.botao_aplicar.clicked.connect(self._aplicar_na_planta)
        for b in (self.botao_salvar, self.botao_apagar, self.botao_aplicar):
            esquerda.addWidget(b)
        meio.addLayout(esquerda, 1)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("estilosPartes")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        meio.addWidget(self.tabela, 3)
        coluna.addLayout(meio, 1)
        coluna.addWidget(QLabel("Estilo de cada categoria de pavimento (a planta recebe sozinha o da categoria):"))
        self.categorias = QTableWidget(len(TIPOS_PAVIMENTO), 2)
        self.categorias.setObjectName("estilosCategorias")
        self.categorias.setHorizontalHeaderLabels(("Categoria", "Estilo"))
        self.categorias.verticalHeader().setVisible(False)
        self.categorias.setMaximumHeight(170)
        coluna.addWidget(self.categorias)
        caixa = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        caixa.accepted.connect(self._aceitar)
        caixa.rejected.connect(self.reject)
        coluna.addWidget(caixa)
        self._montar_lista(estilo_da_planta)
        self._montar_categorias()

    # --- lista ---------------------------------------------------------------------------------------------------
    def nomes(self) -> list[str]:
        return list(es.todos(self._dados))

    def _montar_lista(self, atual: str) -> None:
        self.lista.blockSignals(True)
        self.lista.clear()
        for nome in self.nomes():
            item = QListWidgetItem(f"{nome} (programa)" if nome in es.PADROES else nome)
            item.setData(Qt.ItemDataRole.UserRole, nome)
            self.lista.addItem(item)
        nomes = self.nomes()
        # JA.4 (15/12/2026): a tabela (93 partes × 3 caixas) montada uma vez; antes o `currentRowChanged` montava e a
        # linha de baixo montava de novo (Estilos de plotagem 0,7–1,3 s na OBRA-7). A 2ª montagem gravava no estilo
        # mostrado o que a 1ª pôs na tabela: o mesmo passo segue abaixo, sem refazer as caixas
        self.lista.setCurrentRow(nomes.index(atual) if atual in nomes else 0)
        self.lista.blockSignals(False)
        self._montar_tabela()
        nome = self._mostrado
        if nome and nome not in es.PADROES and nome in self.nomes() and self.tabela.rowCount():
            self._dados = es.com_estilo_salvo(self._dados, nome, self.estilo_da_tabela())

    def estilo_atual(self) -> str:
        item = self.lista.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else es.FORMAS

    # --- tabela das partes ---------------------------------------------------------------------------------------
    def _montar_tabela(self) -> None:
        antes = self._mostrado
        if antes and antes not in es.PADROES and antes in self.nomes() and self.tabela.rowCount():
            self._dados = es.com_estilo_salvo(self._dados, antes, self.estilo_da_tabela())
        nome = self.estilo_atual()
        self._mostrado = nome
        estilo = es.todos(self._dados).get(nome, {})
        do_programa = nome in es.PADROES
        self.botao_apagar.setEnabled(not do_programa)
        linhas = [(o, p) for o, partes in ep.PARTES.items() for p in partes]
        t = self.tabela
        # RR.11 (15/12/2026): trocar de estilo reaproveita as caixas da tabela (antes, ~290 caixas novas a cada
        # troca e na abertura: estilos de plotagem 1,6–1,9 s até aparecer)
        reusar = t.rowCount() == len(linhas) and t.cellWidget(0, 5) is not None
        t.setRowCount(len(linhas))
        for i, (objeto, parte) in enumerate(linhas):
            for j, texto in ((0, objeto), (1, ep.NOMES_PARTES.get(parte, parte))):
                item = QTableWidgetItem(texto)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                t.setItem(i, j, item)
            mud = estilo.get(es.chave(objeto, parte), {})
            visivel = QTableWidgetItem()
            visivel.setFlags(Qt.ItemFlag.ItemIsUserCheckable | (Qt.ItemFlag.NoItemFlags if do_programa
                                                                 else Qt.ItemFlag.ItemIsEnabled))
            ve = mud.get("visivel", self._visivel_no_esquema(objeto, parte))
            visivel.setCheckState(Qt.CheckState.Checked if ve else Qt.CheckState.Unchecked)
            t.setItem(i, 2, visivel)
            if reusar:
                linha, hachura, cor = t.cellWidget(i, 3), t.cellWidget(i, 4), t.cellWidget(i, 5)
            else:
                linha = QComboBox()
                linha.addItems([DO_ESQUEMA, *ep.TIPOS_LINHA])
                t.setCellWidget(i, 3, linha)
                hachura = QComboBox()                      # 22/11/2026 00h28: padrão da hachura de preenchimento
                hachura.addItems([DO_ESQUEMA, *ep.PADROES_HACHURA])
                t.setCellWidget(i, 4, hachura)
                cor = QSpinBox()                           # nível da cor: −1 = do esquema, 0 = sem hachura
                cor.setRange(-1, 255)
                cor.setSpecialValueText(DO_ESQUEMA)
                t.setCellWidget(i, 5, cor)
            linha.setCurrentText(mud.get("estilo_linha", DO_ESQUEMA))
            linha.setEnabled(not do_programa)
            hachura.setCurrentText(mud.get("hachura_padrao", DO_ESQUEMA))
            hachura.setEnabled(not do_programa)
            cor.setValue(int(mud.get("hachura_nivel", -1)))
            cor.setEnabled(not do_programa)
        if not reusar:
            t.resizeColumnsToContents()

    def _visivel_no_esquema(self, objeto: str, parte: str) -> bool:
        return self._esquema.propriedades(objeto, parte, "formas").visivel

    def estilo_da_tabela(self) -> dict:
        """O estilo como está na tabela (só as partes que mudam)."""
        saida: dict[str, dict] = {}
        linhas = [(o, p) for o, partes in ep.PARTES.items() for p in partes]
        for i, (objeto, parte) in enumerate(linhas):
            mud = {}
            ve = self.tabela.item(i, 2).checkState() == Qt.CheckState.Checked
            if ve != self._visivel_no_esquema(objeto, parte):     # liga ou desliga a parte
                mud["visivel"] = ve
            linha = self.tabela.cellWidget(i, 3).currentText()
            if linha != DO_ESQUEMA:
                mud["estilo_linha"] = linha
            hachura = self.tabela.cellWidget(i, 4).currentText()
            if hachura != DO_ESQUEMA:
                mud["hachura_padrao"] = hachura
            nivel = self.tabela.cellWidget(i, 5).value()
            if nivel >= 0:
                mud["hachura_nivel"] = int(nivel)
            if mud:
                saida[es.chave(objeto, parte)] = mud
        return saida

    def definir_parte(self, objeto: str, parte: str, visivel: bool | None = None, linha: str | None = None,
                      hachura: str | None = None, cor_hachura: int | None = None) -> None:
        """Muda uma parte na tabela (também para os testes)."""
        linhas = [(o, p) for o, partes in ep.PARTES.items() for p in partes]
        i = linhas.index((objeto, parte))
        if visivel is not None:
            self.tabela.item(i, 2).setCheckState(Qt.CheckState.Checked if visivel else Qt.CheckState.Unchecked)
        if linha is not None:
            self.tabela.cellWidget(i, 3).setCurrentText(linha)
        if hachura is not None:
            self.tabela.cellWidget(i, 4).setCurrentText(hachura)
        if cor_hachura is not None:
            self.tabela.cellWidget(i, 5).setValue(cor_hachura)

    # --- ações ---------------------------------------------------------------------------------------------------
    def _guardar_edicao(self) -> None:
        """A tabela de um estilo do usuário vai para os dados (OK)."""
        nome = self._mostrado
        if nome not in es.PADROES and nome in self.nomes():
            self._dados = es.com_estilo_salvo(self._dados, nome, self.estilo_da_tabela())

    def salvar_como(self) -> bool:
        base = self.estilo_atual()
        nome, ok = self._perguntar_nome("Salvar estilo de plotagem", "Nome do estilo:",
                                        base if base not in es.PADROES else f"{base} (meu)")
        nome = (nome or "").strip()
        if not ok or not nome:
            return False
        try:
            self._dados = es.com_estilo_salvo(self._dados, nome, self.estilo_da_tabela())
        except es.EstilosInvalidos as erro:
            QMessageBox.warning(self, "Estilo não salvo", "\n".join(erro.erros))
            return False
        self._mostrado = None                               # a edição foi para o estilo novo
        self._montar_lista(nome)
        self._montar_categorias()
        return True

    def apagar(self) -> None:
        nome = self.estilo_atual()
        if nome in es.PADROES:
            return
        self._dados = es.sem_estilo(self._dados, nome)
        self._mostrado = None
        self._montar_lista(es.FORMAS)
        self._montar_categorias()

    def _aplicar_na_planta(self) -> None:
        self.aplicar_na_planta = self.estilo_atual()

    # --- categorias ----------------------------------------------------------------------------------------------
    def _montar_categorias(self) -> None:
        for i, categoria in enumerate(TIPOS_PAVIMENTO):
            item = QTableWidgetItem(categoria)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.categorias.setItem(i, 0, item)
            combo = QComboBox()
            combo.addItems(self.nomes())
            combo.setCurrentText(es.da_categoria(self._dados, categoria))
            self.categorias.setCellWidget(i, 1, combo)
        self.categorias.setColumnWidth(0, 160)
        self.categorias.setColumnWidth(1, 260)

    def definir_categoria(self, categoria: str, nome: str) -> None:
        self.categorias.cellWidget(TIPOS_PAVIMENTO.index(categoria), 1).setCurrentText(nome)

    def dados(self) -> dict:
        """Os estilos do usuário e a tabela das categorias, como estão na janela."""
        self._guardar_edicao()
        novo = copy.deepcopy(self._dados)
        for i, categoria in enumerate(TIPOS_PAVIMENTO):
            novo = es.com_categoria(novo, categoria, self.categorias.cellWidget(i, 1).currentText())
        if not novo.get("por_categoria"):
            novo.pop("por_categoria", None)
        if not novo.get("estilos"):
            novo.pop("estilos", None)
        return novo

    def alterado(self) -> bool:
        return self.dados() != self._original

    def _aceitar(self) -> None:
        try:
            self.dados()
        except es.EstilosInvalidos as erro:
            QMessageBox.warning(self, "Estilos inválidos", "\n".join(erro.erros))
            return
        self.accept()
