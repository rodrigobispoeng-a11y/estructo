"""Anotações e compatibilização do edifício (D.2O.1, pedidos ANO-01 e ANO-04 de 07/11/2026).

Lista à esquerda (título, categoria, status, autor, data), ficha da anotação escolhida à direita e um
resumo por status. A área escolhida no topo separa as anotações internas da compatibilização de cada
disciplina (EST × ARQ, EST × HID…). A captura de tela que origina a anotação entra com as vistas (G02);
aqui a origem fica registrada. OK grava tudo numa alteração só (desfazer com Ctrl+Z).
"""
from __future__ import annotations

import copy
import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo.modelo import Edificio, Projeto
from estructo.modelo.anotacoes import (
    CATEGORIAS_ANOTACAO, DESCRICAO_DISCIPLINA, DISCIPLINAS, ORIGENS_ANOTACAO, STATUS_ANOTACAO, Anotacao,
    contagem_por_status, da_area,
)
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES

COLUNAS = ("Título", "Categoria", "Status", "Autor", "Data", "Elemento")
INTERNAS = "Anotações internas"
TODOS_STATUS = "Todos os status"
ABERTAS = "Abertas (pendente ou em análise)"


def rotulo_area(disciplina: str) -> str:
    return INTERNAS if not disciplina else f"Compatibilização {disciplina} ({DESCRICAO_DISCIPLINA[disciplina]})"


class SubstituirAnotacoes(QUndoCommand):
    def __init__(self, projeto: Projeto, edificio: Edificio, anotacoes: list[Anotacao]) -> None:
        super().__init__(f"Alterar anotações de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.anotacoes), copy.deepcopy(anotacoes)

    def _aplicar(self, anotacoes) -> None:
        self.edificio.anotacoes = copy.deepcopy(anotacoes)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class SubstituirModelosIFC(QUndoCommand):
    """IFC das disciplinas do edifício (compatibilização 3D, 27/11/2026): carregar, estilo e remover, com desfazer."""

    def __init__(self, projeto: Projeto, edificio: Edificio, modelos: list) -> None:
        super().__init__(f"Alterar IFC das disciplinas de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.modelos_ifc), copy.deepcopy(modelos)

    def _aplicar(self, modelos) -> None:
        self.edificio.modelos_ifc = copy.deepcopy(modelos)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class SubstituirVistasSalvas(QUndoCommand):
    """Vistas salvas da vista 3D do edifício (28/11/2026): salvar, atualizar, renomear, ordem e excluir, com desfazer."""

    def __init__(self, projeto: Projeto, edificio: Edificio, vistas: list) -> None:
        super().__init__(f"Alterar vistas salvas de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.vistas_salvas), copy.deepcopy(vistas)

    def _aplicar(self, vistas) -> None:
        self.edificio.vistas_salvas = copy.deepcopy(vistas)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class SubstituirCaixasCorte(QUndoCommand):
    """Caixas de corte salvas da vista 3D do edifício (28/11/2026): salvar, atualizar, renomear, marcar para a prancha
    e excluir, com desfazer."""

    def __init__(self, projeto: Projeto, edificio: Edificio, caixas: list) -> None:
        super().__init__(f"Alterar caixas de corte de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.caixas_corte), copy.deepcopy(caixas)

    def _aplicar(self, caixas) -> None:
        self.edificio.caixas_corte = copy.deepcopy(caixas)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class SubstituirGrupos3D(QUndoCommand):
    """Grupos do organizador da vista 3D (28/11/2026): criar, cor, olho, editar e excluir, com desfazer."""

    def __init__(self, projeto: Projeto, edificio: Edificio, grupos: list, ao_aplicar=None) -> None:
        super().__init__(f"Alterar grupos do organizador de {edificio.nome}")
        self.projeto, self.edificio, self.ao_aplicar = projeto, edificio, ao_aplicar
        self.antes, self.depois = copy.deepcopy(edificio.grupos_3d), copy.deepcopy(grupos)

    def _aplicar(self, grupos) -> None:
        self.edificio.grupos_3d = copy.deepcopy(grupos)
        self.projeto.registrar_alteracao()
        if self.ao_aplicar is not None:        # o desfazer volta as cores e o olho nas vistas 3D abertas
            self.ao_aplicar(self.edificio)

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaAnotacoes(QDialog):
    def __init__(self, projeto: Projeto, edificio: Edificio, disciplina: str = "",
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaAnotacoes")
        self.setWindowTitle(f"Anotações e compatibilização — {edificio.nome}")
        self.resize(1080, 620)
        self.edificio = edificio
        self.anotacoes: list[Anotacao] = copy.deepcopy(edificio.anotacoes)
        self._original = copy.deepcopy(edificio.anotacoes)
        self.autor = projeto.obra.autores[0] if projeto.obra.autores else ""
        self.hoje = datetime.date.today().strftime("%d/%m/%Y")
        self.titulos_planta = {p.id: p.nome for p in edificio.pavimentos}
        self._visiveis: list[Anotacao] = []
        self._preenchendo = False

        coluna = QVBoxLayout(self)
        topo = QHBoxLayout()
        self.area = QComboBox()
        self.area.setObjectName("areaAnotacoes")
        for d in ("", *DISCIPLINAS):
            self.area.addItem(rotulo_area(d), d)
        self.area.setCurrentIndex(max(self.area.findData(disciplina), 0))
        self.filtro_status = QComboBox()
        self.filtro_status.setObjectName("filtroStatusAnotacoes")
        self.filtro_status.addItems((TODOS_STATUS, ABERTAS, *STATUS_ANOTACAO))
        topo.addWidget(QLabel("Área"))
        topo.addWidget(self.area, 1)
        topo.addWidget(QLabel("Status"))
        topo.addWidget(self.filtro_status)
        coluna.addLayout(topo)

        divisor = QSplitter(Qt.Orientation.Horizontal)
        esquerda = QWidget()
        col_esq = QVBoxLayout(esquerda)
        col_esq.setContentsMargins(0, 0, 0, 0)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaAnotacoes")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabela.verticalHeader().hide()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        col_esq.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_nova = QPushButton("Nova anotação")
        self.botao_nova.setObjectName("novaAnotacao")
        self.botao_excluir = QPushButton("Excluir")
        self.botao_excluir.setObjectName("excluirAnotacao")
        botoes.addWidget(self.botao_nova)
        botoes.addWidget(self.botao_excluir)
        botoes.addStretch(1)
        col_esq.addLayout(botoes)
        divisor.addWidget(esquerda)

        self.ficha = QWidget()
        self.ficha.setObjectName("fichaAnotacao")
        form = QFormLayout(self.ficha)
        self.campo_titulo = QLineEdit()
        self.campo_titulo.setPlaceholderText("Ex.: Furo da tubulação de esgoto na V12")
        self.campo_categoria = QComboBox()
        self.campo_categoria.addItems(CATEGORIAS_ANOTACAO)
        self.campo_status = QComboBox()
        self.campo_status.addItems(STATUS_ANOTACAO)
        self.campo_origem = QComboBox()
        self.campo_origem.addItems(ORIGENS_ANOTACAO)
        self.campo_planta = QComboBox()
        self.campo_planta.addItem("—", "")
        for pid, nome in self.titulos_planta.items():
            self.campo_planta.addItem(nome, pid)
        self.campo_elemento = QLineEdit()
        self.campo_elemento.setPlaceholderText("Ex.: P1, V12, L3")
        self.campo_autor = QLineEdit()
        self.campo_data = QLineEdit()
        self.campo_data.setPlaceholderText("dd/mm/aaaa")
        self.campo_descricao = QPlainTextEdit()
        self.campo_descricao.setPlaceholderText("O que precisa ser feito ou respondido")
        self.captura = QLabel()
        self.captura.setWordWrap(True)
        self.captura.setStyleSheet(f"color:{CORES.texto_secundario};")
        form.addRow("Título", self.campo_titulo)
        form.addRow("Categoria", self.campo_categoria)
        form.addRow("Status", self.campo_status)
        form.addRow("Origem", self.campo_origem)
        form.addRow("Planta", self.campo_planta)
        form.addRow("Elemento", self.campo_elemento)
        form.addRow("Autor", self.campo_autor)
        form.addRow("Data", self.campo_data)
        form.addRow("Descrição", self.campo_descricao)
        form.addRow("", self.captura)
        divisor.addWidget(self.ficha)
        divisor.setSizes([620, 440])
        coluna.addWidget(divisor, 1)

        self.resumo = QLabel()
        self.resumo.setObjectName("resumoAnotacoes")
        self.resumo.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.resumo)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self.area.currentIndexChanged.connect(lambda *_: self._listar())
        self.filtro_status.currentIndexChanged.connect(lambda *_: self._listar())
        self.tabela.currentCellChanged.connect(lambda *_: self._preencher_ficha())
        self.botao_nova.clicked.connect(lambda: self.nova())
        self.botao_excluir.clicked.connect(self.excluir)
        for campo in (self.campo_titulo, self.campo_elemento, self.campo_autor, self.campo_data):
            campo.textEdited.connect(lambda *_: self._gravar_ficha())
        for campo in (self.campo_categoria, self.campo_status, self.campo_origem, self.campo_planta):
            campo.currentIndexChanged.connect(lambda *_: self._gravar_ficha())
        self.campo_descricao.textChanged.connect(self._gravar_ficha)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._listar()
        self._atualizar_ok()

    # --- dados ---------------------------------------------------------------------------
    @property
    def disciplina(self) -> str:
        return self.area.currentData() or ""

    def atual(self) -> Anotacao | None:
        r = self.tabela.currentRow()
        return self._visiveis[r] if 0 <= r < len(self._visiveis) else None

    def nova(self, titulo: str = "") -> Anotacao:
        """Anotação nova na área escolhida, com autor (1º autor da obra) e data de hoje."""
        a = Anotacao(titulo=titulo or "Nova anotação", autor=self.autor, data=self.hoje, disciplina=self.disciplina)
        self.anotacoes.append(a)
        if self.filtro_status.currentText() not in (TODOS_STATUS, ABERTAS, a.status):
            self.filtro_status.setCurrentText(TODOS_STATUS)
        self._listar(selecionar=a)
        self.campo_titulo.setFocus()
        self.campo_titulo.selectAll()
        self._atualizar_ok()
        return a

    def excluir(self) -> None:
        a = self.atual()
        if a is not None:
            self.anotacoes.remove(a)
            self._listar()
            self._atualizar_ok()

    def alterado(self) -> bool:
        return self.anotacoes != self._original

    # --- tela ----------------------------------------------------------------------------
    def _listar(self, selecionar: Anotacao | None = None) -> None:
        da = da_area(self.anotacoes, self.disciplina)
        filtro = self.filtro_status.currentText()
        if filtro == ABERTAS:
            visiveis = [a for a in da if a.aberta]
        elif filtro in STATUS_ANOTACAO:
            visiveis = [a for a in da if a.status == filtro]
        else:
            visiveis = list(da)
        anterior = selecionar or self.atual()
        self._visiveis = visiveis
        self.tabela.blockSignals(True)
        self.tabela.setRowCount(len(visiveis))
        for r, a in enumerate(visiveis):
            self._escrever_linha(r, a)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabela.blockSignals(False)
        if visiveis:
            self.tabela.selectRow(visiveis.index(anterior) if anterior in visiveis else 0)
        self._preencher_ficha()
        self._atualizar_resumo()

    def _atualizar_resumo(self) -> None:
        contagem = contagem_por_status(da_area(self.anotacoes, self.disciplina))
        partes = [f"{n} {s.lower()}" for s, n in contagem.items() if n]
        self.resumo.setText(f"{rotulo_area(self.disciplina)}: " + (", ".join(partes) if partes else "nenhuma anotação")
                            + ". A captura de tela que origina a anotação entra com as vistas (G02).")

    def _escrever_linha(self, r: int, a: Anotacao) -> None:
        for k, texto in enumerate((a.titulo, a.categoria, a.status, a.autor, a.data, a.elemento)):
            celula = QTableWidgetItem(texto)
            celula.setToolTip(a.descricao or a.titulo)
            self.tabela.setItem(r, k, celula)

    def _preencher_ficha(self) -> None:
        a = self.atual()
        self.ficha.setEnabled(a is not None)
        self.botao_excluir.setEnabled(a is not None)
        self._preenchendo = True
        a = a or Anotacao(titulo="", categoria=CATEGORIAS_ANOTACAO[0])
        self.campo_titulo.setText(a.titulo)
        self.campo_categoria.setCurrentText(a.categoria)
        self.campo_status.setCurrentText(a.status)
        self.campo_origem.setCurrentText(a.origem)
        if a.pavimento_id and self.campo_planta.findData(a.pavimento_id) < 0:   # planta apagada: não perde o vínculo
            self.campo_planta.addItem("(planta removida)", a.pavimento_id)
        self.campo_planta.setCurrentIndex(max(self.campo_planta.findData(a.pavimento_id), 0))
        self.campo_elemento.setText(a.elemento)
        self.campo_autor.setText(a.autor)
        self.campo_data.setText(a.data)
        self.campo_descricao.setPlainText(a.descricao)
        self.captura.setText(f"Captura: {a.captura}" if a.captura else "Sem captura de tela (entra no G02).")
        self._preenchendo = False

    def _gravar_ficha(self) -> None:
        a = self.atual()
        if a is None or self._preenchendo:
            return
        a.titulo = self.campo_titulo.text()
        a.categoria = self.campo_categoria.currentText()
        a.status = self.campo_status.currentText()
        a.origem = self.campo_origem.currentText()
        a.pavimento_id = self.campo_planta.currentData() or ""
        a.elemento = self.campo_elemento.text().strip()
        a.autor = self.campo_autor.text()
        a.data = self.campo_data.text()
        a.descricao = self.campo_descricao.toPlainText()
        self._escrever_linha(self.tabela.currentRow(), a)   # a linha fica até mudar o filtro (não some ao editar)
        self._atualizar_resumo()
        self._atualizar_ok()

    def _atualizar_ok(self) -> None:
        sem_titulo = any(not x.titulo.strip() for x in self.anotacoes)
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not sem_titulo)
        self.barra.motivo.setText("Toda anotação precisa de título." if sem_titulo else
                                  "" if alterado else "Nada alterado")
