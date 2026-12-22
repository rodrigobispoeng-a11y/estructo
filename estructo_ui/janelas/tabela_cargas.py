"""Biblioteca de cargas (D.2C, docs/cargas/TABELA-CARGAS.md seção 3): consulta e escolha.

Árvore tabela › categoria à esquerda, cargas à direita na unidade do perfil (tf/m², tf/m, tf e
tf/m³ no perfil TQS), busca por texto, natureza (permanente ou variável) e a origem completa da
carga selecionada. Em modo de escolha, OK devolve a carga e a sua origem; a entrada de cargas no
modelo (etapa Cargas) usa esse modo quando existir.

CT.1 (22/12/2026): com os catálogos da instalação (`catalogo`), a lista «Tabela» oferece sem importar nada as tabelas de
norma e as cargas por código (permanente e variável juntas em cada código). `biblioteca` continua sendo a tabela
importada pelo usuário, a única que a janela grava; `atual` é a que está na tela.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton, QSplitter,
    QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from estructo.cargas import biblioteca as bc
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Descrição", "Valor", "Unidade", "Aplicação", "Natureza")
COLUNAS_CODIGO = ("Código", "Descrição", "Permanente", "Variável", "Unidade", "Aplicação")
TODAS = "Todas as tabelas"
IMPORTADA, POR_CODIGO = "importada", "codigo"
ROTULOS_TABELA = {"NBR-6120-2018.DAT": "NBR 6120:2018", "ASCE-07-2016.DAT": "ASCE 7:2016"}


class JanelaTabelaCargas(QDialog):
    _ultima_tabela = ""             # no modo de escolha, a janela reabre na tabela de onde saiu a última carga

    def __init__(self, biblioteca: bc.BibliotecaCargas | None, perfil: str = "TQS", pai: QWidget | None = None,
                 *, escolher: bool = False, pasta: str = "", catalogo=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaTabelaCargas")
        self.setWindowTitle("Escolher carga da biblioteca" if escolher else "Biblioteca de cargas")
        self.resize(1000, 620)
        self.biblioteca = biblioteca
        self.perfil = perfil
        self.escolher = escolher
        self.pasta = pasta
        self.alterado = False
        self.catalogo = catalogo
        self._visiveis: list = []           # `bc.CargaTabela`, ou `CargaCodigo` nas cargas por código

        coluna = QVBoxLayout(self)
        linha = QHBoxLayout()
        self.rotulo_fonte = QLabel("Tabela")
        self.fonte = QComboBox()
        self.fonte.setObjectName("fonteCargas")
        linha.addWidget(self.rotulo_fonte)
        linha.addWidget(self.fonte)
        linha.addStretch(1)
        coluna.addLayout(linha)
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
        pintar(self.avisos, lambda: f"color:{CORES.texto_secundario};")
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

        self._encher_fontes(self._ultima_tabela if escolher else "")
        self.fonte.currentIndexChanged.connect(lambda *_: self._montar())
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
        self._encher_fontes(IMPORTADA)
        self._montar()
        return True

    def remover(self) -> None:
        self.biblioteca = None
        self.alterado = True
        self._encher_fontes()
        self._montar()

    def _encher_fontes(self, escolhida: str = "") -> None:
        """A lista «Tabela»: a importada pelo usuário primeiro, depois as do catálogo. Só aparece com o que escolher."""
        self.fonte.blockSignals(True)
        self.fonte.clear()
        if self.biblioteca is not None:
            nome = Path(self.biblioteca.arquivo).name if self.biblioteca.arquivo else "(sem arquivo)"
            self.fonte.addItem(f"{nome} (importada)", IMPORTADA)
        for t in self.catalogo.tabelas if self.catalogo else ():
            nome = Path(t.arquivo).name
            self.fonte.addItem(ROTULOS_TABELA.get(nome, nome), nome)
        if self.catalogo and self.catalogo.por_codigo:
            self.fonte.addItem("Cargas por código", POR_CODIGO)
        self.fonte.setCurrentIndex(max(self.fonte.findData(escolhida), 0) if self.fonte.count() else -1)
        self.fonte.blockSignals(False)
        for w in (self.rotulo_fonte, self.fonte):
            w.setVisible(self.fonte.count() > 1)

    @property
    def atual(self) -> bc.BibliotecaCargas | None:
        """A tabela de cargas na tela; None nas cargas por código ou sem tabela nenhuma."""
        chave = self.fonte.currentData()
        if chave == IMPORTADA:
            return self.biblioteca
        return next((t for t in (self.catalogo.tabelas if self.catalogo else ())
                     if Path(t.arquivo).name == chave), None)

    @property
    def por_codigo(self) -> bool:
        return self.fonte.currentData() == POR_CODIGO

    def _linha_escolhida(self):
        r = self.tabela.currentRow()
        return self._visiveis[r] if 0 <= r < len(self._visiveis) else None

    def carga_escolhida(self) -> bc.CargaTabela | None:
        """A carga da tabela na tela; None nas cargas por código (`codigo_escolhido`)."""
        return None if self.por_codigo else self._linha_escolhida()

    def codigo_escolhido(self):
        """A `catalogos.CargaCodigo` escolhida, com as duas parcelas; None nas tabelas de cargas."""
        return self._linha_escolhida() if self.por_codigo else None

    def origem_escolhida(self) -> bc.OrigemCarga | None:
        carga = self.carga_escolhida()
        return self.atual.origem(carga) if carga is not None and self.atual else None

    def accept(self) -> None:
        if self.escolher:
            JanelaTabelaCargas._ultima_tabela = self.fonte.currentData() or ""
        super().accept()

    # --- tela ----------------------------------------------------------------------------
    def _montar(self) -> None:
        self.arvore.blockSignals(True)
        self.arvore.clear()
        b = self.atual
        self.botao_remover.setEnabled(b is not None and b is self.biblioteca)
        self.arvore.setVisible(not self.por_codigo)
        colunas = COLUNAS_CODIGO if self.por_codigo else COLUNAS
        self.tabela.setRowCount(0)
        self.tabela.setColumnCount(len(colunas))
        self.tabela.setHorizontalHeaderLabels(colunas)
        if self.por_codigo:
            self.resumo.setText(f"Cargas por código: {len(self.catalogo.por_codigo)} cargas, cada uma com a parcela "
                                f"permanente e a variável, na unidade do perfil {self.perfil}. A de parede vale por m² "
                                "e é multiplicada pela altura informada ao lançar.")
            self.avisos.setText("")
        elif b is None:
            self.resumo.setText("Nenhuma tabela de cargas importada. Use \"Importar tabela de cargas\" com o "
                                "arquivo do escritório. O arquivo da "
                                "NBR 6120 não vem com o Estructo.")
            self.avisos.setText("")
        else:
            nome = Path(b.arquivo).name if b.arquivo else "(sem arquivo)"
            if b is not self.biblioteca:
                nome = ROTULOS_TABELA.get(nome, nome)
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
        if self.catalogo and self.catalogo.avisos:
            self.avisos.setText(" • ".join(t for t in (self.avisos.text(), *self.catalogo.avisos) if t))
        self.arvore.blockSignals(False)
        self._filtrar()

    def _filtrar(self) -> None:
        if self.por_codigo:
            self._filtrar_codigos()
            return
        b = self.atual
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
        self.tabela.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        if cargas:
            self.tabela.selectRow(0)
        self._mostrar_origem()

    def _filtrar_codigos(self) -> None:
        termos = bc.normalizar(self.busca.text()).split()
        itens = [c for c in self.catalogo.por_codigo
                 if all(t in bc.normalizar(f"{c.codigo} {c.descricao}") for t in termos)]
        self._visiveis = itens
        self.tabela.setRowCount(len(itens))
        for r, c in enumerate(itens):
            unidade = unidade_de_apresentacao(c.grandeza, self.perfil)
            valores = (formatar_numero(de_interna(v, c.grandeza, unidade), 3) for v in (c.permanente, c.variavel))
            for k, texto in enumerate((c.codigo, c.descricao, *valores, unidade, c.aplicacao)):
                celula = QTableWidgetItem(texto)
                if k in (2, 3):
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(r, k, celula)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        if itens:
            self.tabela.selectRow(0)
        self._mostrar_origem()

    def _mostrar_origem(self) -> None:
        carga = self._linha_escolhida()
        origem = self.origem_escolhida()
        if self.por_codigo and carga is not None:
            self.origem.setText(f"Origem: Cargas por código › {carga.codigo}: permanente "
                                f"{formatar_numero(carga.permanente_tf, 3)} e variável "
                                f"{formatar_numero(carga.variavel_tf, 3)} {carga.unidade_arquivo}")
        elif carga is None or origem is None:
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
