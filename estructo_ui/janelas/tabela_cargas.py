"""Biblioteca de cargas (D.2C, docs/cargas/TABELA-CARGAS.md seção 3): consulta e escolha.

Árvore tabela › categoria à esquerda, cargas à direita na unidade do perfil (tf/m², tf/m, tf e
tf/m³ no perfil TQS), busca por texto, natureza (permanente ou variável) e a origem completa da
carga selecionada. Em modo de escolha, OK devolve a carga e a sua origem; a entrada de cargas no
modelo (etapa Cargas) usa esse modo quando existir.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton, QSplitter,
    QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from estructo.cargas import biblioteca as bc
from estructo.unidades import formatar_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES

COLUNAS = ("Descrição", "Valor", "Unidade", "Aplicação", "Natureza")
TODAS = "Todas as tabelas"


class JanelaTabelaCargas(QDialog):
    def __init__(self, biblioteca: bc.BibliotecaCargas | None, perfil: str = "TQS", pai: QWidget | None = None,
                 *, escolher: bool = False, pasta: str = "") -> None:
        super().__init__(pai)
        self.setObjectName("janelaTabelaCargas")
        self.setWindowTitle("Escolher carga da biblioteca" if escolher else "Biblioteca de cargas")
        self.resize(1000, 620)
        self.biblioteca = biblioteca
        self.perfil = perfil
        self.escolher = escolher
        self.pasta = pasta
        self.alterado = False
        self._visiveis: list[bc.CargaTabela] = []

        coluna = QVBoxLayout(self)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoCargas")
        self.resumo.setWordWrap(True)
        coluna.addWidget(self.resumo)
        self.busca = QLineEdit()
        self.busca.setObjectName("buscaCargas")
        self.busca.setPlaceholderText("Buscar carga (ex.: sacada, porcelanato)")
        self.busca.setClearButtonEnabled(True)
        coluna.addWidget(self.busca)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreCargas")
        self.arvore.setHeaderHidden(True)
        divisor.addWidget(self.arvore)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaCargas")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela.verticalHeader().hide()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        divisor.addWidget(self.tabela)
        divisor.setSizes([320, 680])
        coluna.addWidget(divisor, 1)
        self.origem = QLabel()
        self.origem.setObjectName("origemCarga")
        self.origem.setWordWrap(True)
        self.origem.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        coluna.addWidget(self.origem)
        self.avisos = QLabel()
        self.avisos.setWordWrap(True)
        self.avisos.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.avisos)
        botoes = QHBoxLayout()
        self.botao_importar = QPushButton("Importar tabela de cargas…")
        self.botao_remover = QPushButton("Remover")
        botoes.addWidget(self.botao_importar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Escolher" if escolher else "OK")
        coluna.addWidget(self.barra)

        self.busca.textChanged.connect(lambda *_: self._filtrar())
        self.arvore.currentItemChanged.connect(lambda *_: self._filtrar())
        self.tabela.currentCellChanged.connect(lambda *_: self._mostrar_origem())
        self.tabela.cellDoubleClicked.connect(lambda *_: self.barra.botao_aplicar.click())
        self.botao_importar.clicked.connect(lambda: self.importar())
        self.botao_remover.clicked.connect(self.remover)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._montar()

    # --- dados ---------------------------------------------------------------------------
    def importar(self, caminho: str | None = None) -> bool:
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(self, "Importar tabela de cargas", self.pasta,
                                                     "Tabela de cargas (*.DAT *.dat);;Todos (*)")
            if not caminho:
                return False
        try:
            nova = bc.ler_arquivo(caminho)
        except (OSError, bc.ArquivoCargasInvalido) as erro:
            QMessageBox.critical(self, "Tabela de cargas inválida", f"{Path(caminho).name}\n\n{erro}")
            return False
        self.biblioteca = nova
        self.alterado = True
        self._montar()
        return True

    def remover(self) -> None:
        self.biblioteca = None
        self.alterado = True
        self._montar()

    def carga_escolhida(self) -> bc.CargaTabela | None:
        r = self.tabela.currentRow()
        return self._visiveis[r] if 0 <= r < len(self._visiveis) else None

    def origem_escolhida(self) -> bc.OrigemCarga | None:
        carga = self.carga_escolhida()
        return self.biblioteca.origem(carga) if carga is not None and self.biblioteca else None

    # --- tela ----------------------------------------------------------------------------
    def _montar(self) -> None:
        self.arvore.blockSignals(True)
        self.arvore.clear()
        b = self.biblioteca
        self.botao_remover.setEnabled(b is not None)
        if b is None:
            self.resumo.setText("Nenhuma tabela de cargas importada. Use \"Importar tabela de cargas\" com o "
                                "arquivo do escritório (formato da tabela de cargas do TQS). O arquivo da "
                                "NBR 6120 não vem com o Estructo (DUVIDAS D-09).")
            self.avisos.setText("")
        else:
            nome = Path(b.arquivo).name if b.arquivo else "(sem arquivo)"
            self.resumo.setText(f"{nome}: {len(b.tabelas)} tabelas, {b.categorias()} categorias, "
                                f"{len(b.cargas())} cargas. Valores na unidade do perfil {self.perfil}; "
                                "o valor do arquivo fica na origem.")
            self.avisos.setText("Avisos da leitura: " + " • ".join(b.avisos) if b.avisos else "")
            raiz = QTreeWidgetItem([TODAS])
            raiz.setData(0, Qt.ItemDataRole.UserRole, None)
            self.arvore.addTopLevelItem(raiz)
            for t in b.tabelas:
                natureza = "variável" if t.variavel else "permanente"
                item_t = QTreeWidgetItem([f"{t.nome} ({natureza})"])
                item_t.setData(0, Qt.ItemDataRole.UserRole, (t.nome, None))
                for categoria in dict.fromkeys(c.categoria for c in t.cargas):
                    item_c = QTreeWidgetItem([categoria])
                    item_c.setData(0, Qt.ItemDataRole.UserRole, (t.nome, categoria))
                    item_t.addChild(item_c)
                raiz.addChild(item_t)
            raiz.setExpanded(True)
            self.arvore.setCurrentItem(raiz)
        self.arvore.blockSignals(False)
        self._filtrar()

    def _filtrar(self) -> None:
        b = self.biblioteca
        cargas = b.buscar(self.busca.text()) if b else []
        item = self.arvore.currentItem()
        filtro = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
        if filtro is not None:
            tabela, categoria = filtro
            cargas = [c for c in cargas if c.tabela == tabela and (categoria is None or c.categoria == categoria)]
        self._visiveis = cargas
        self.tabela.setRowCount(len(cargas))
        for r, c in enumerate(cargas):
            unidade = unidade_de_apresentacao(c.grandeza, self.perfil)
            textos = (c.descricao, formatar_numero(bc.valor_apresentado(c, unidade), 3), unidade, c.aplicacao,
                      "variável" if c.variavel else "permanente")
            for k, texto in enumerate(textos):
                celula = QTableWidgetItem(texto)
                celula.setToolTip(f"{c.tabela} › {c.categoria} › {c.descricao}")
                if k == 1:
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(r, k, celula)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        if cargas:
            self.tabela.selectRow(0)
        self._mostrar_origem()

    def _mostrar_origem(self) -> None:
        carga = self.carga_escolhida()
        origem = self.origem_escolhida()
        if carga is None or origem is None:
            self.origem.setText("")
        else:
            texto = f"Origem: {origem.texto()}"
            if carga.faixa is not None:
                f = carga.faixa
                limites = (f"{formatar_numero(f.minimo, 1)} < " if f.minimo is not None else "") + \
                    f"{f.variavel} < {formatar_numero(f.maximo, 1)}"
                texto += f" • vale para a faixa {limites} (unidade da categoria)"
            self.origem.setText(texto)
        if self.escolher:
            self.barra.botao_aplicar.setEnabled(carga is not None)
            self.barra.motivo.setText("" if carga is not None else "Escolha uma carga")
        else:
            self.barra.botao_aplicar.setEnabled(self.alterado)
            self.barra.motivo.setText("" if self.alterado else "Nada alterado")
