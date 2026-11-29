"""Criar folha e lista de emissão (D.2O.2, pedidos DOC-02 e DOC-13 de 07/11/2026).

Criar folha: conteúdo, planta, formato e título (sugerido a partir do conteúdo e da planta). A folha vai
para a pasta Desenhos da planta e entra na lista de emissão "Em edição".
Lista de emissão: todas as folhas do edifício com planta, formato, status, revisão e data da última
emissão; filtro por status; trocar o status e emitir as escolhidas (revisão seguinte, data de hoje).
A folha emitida que mudou aparece em vermelho, «Atualizar detalhamento» (P.7g), e o botão gera a revisão com a
descrição dos elementos alterados. OK grava numa alteração só.
"""
from __future__ import annotations

import copy
import datetime

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QColor, QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo.modelo import Edificio, Projeto
from estructo.modelo.emissao import (
    ATUALIZAR, CONTEUDOS_FOLHA, FASES_FOLHA, FORMATOS_FOLHA, LIBERADO_OBRA, ROTULO_ATUALIZAR, STATUS_EMISSAO, Folha, atualizar_detalhamento,
    contagem_por_status, descricao_das_alteracoes, emitir, formatos_preferidos, titulo_sugerido,
)
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Folha", "Planta", "Formato", "Status", "Revisão", "Emitida em", "Fase")
VERMELHO = "#C62828"                 # sinal de «atualizar detalhamento» (DOC-20)
TODOS_STATUS = "Todos os status"
DO_EDIFICIO = "— (edifício todo)"


class SubstituirFolhas(QUndoCommand):
    def __init__(self, projeto: Projeto, edificio: Edificio, folhas: list[Folha], descricao: str) -> None:
        super().__init__(descricao)
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.folhas), copy.deepcopy(folhas)

    def _aplicar(self, folhas) -> None:
        self.edificio.folhas = copy.deepcopy(folhas)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


def _hoje() -> str:
    return datetime.date.today().strftime("%d/%m/%Y")


class DialogoCriarFolha(QDialog):
    def __init__(self, edificio: Edificio, pavimento_id: str = "", pai: QWidget | None = None,
                 escritorio: bool = False, criterios=None) -> None:
        super().__init__(pai)
        self.criterios = criterios        # 25/11/2026: nome padrão e formato preferido por conteúdo
        self.escritorio = escritorio      # P.7o: título sugerido no modelo do escritório («Det. armadura das vigas»)
        self.setObjectName("dialogoCriarFolha")
        self.setWindowTitle(f"Criar folha — {edificio.nome}")
        self.resize(520, 220)
        self.edificio = edificio
        self._titulo_editado = False
        form = QFormLayout(self)
        self.conteudo = QComboBox()
        self.conteudo.addItems(CONTEUDOS_FOLHA)
        self.planta = QComboBox()
        for p in sorted(edificio.pavimentos, key=lambda p: -p.cota):
            self.planta.addItem(p.nome, p.id)
        self.planta.addItem(DO_EDIFICIO, "")
        self.planta.setCurrentIndex(max(self.planta.findData(pavimento_id), 0))
        self.formato = QComboBox()
        self.formato.addItems(FORMATOS_FOLHA)
        self.formato.setCurrentText("A1")
        self.titulo = QLineEdit()
        self.titulo.setObjectName("tituloFolha")
        aviso = QLabel("A folha nasce vazia e “Em edição”: abra-a, use “Puxar detalhes…” e “Sair” › “Salvar” para "
                       "deixá-la aguardando emissão (DOC-18).")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        form.addRow("Conteúdo", self.conteudo)
        form.addRow("Planta", self.planta)
        form.addRow("Formato", self.formato)
        form.addRow("Título", self.titulo)
        form.addRow(aviso)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Criar")
        form.addRow(self.barra)
        self.conteudo.currentIndexChanged.connect(lambda *_: self._sugerir())
        self.conteudo.currentIndexChanged.connect(lambda *_: self._formato_preferido())
        self.planta.currentIndexChanged.connect(lambda *_: self._sugerir())
        self.titulo.textEdited.connect(self._editou_titulo)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._sugerir()
        self._formato_preferido()

    def _editou_titulo(self, texto: str) -> None:
        self._titulo_editado = bool(texto.strip())
        self._atualizar_ok()

    def _sugerir(self) -> None:
        if not self._titulo_editado:
            nome = self.planta.currentText() if self.planta.currentData() else ""
            self.titulo.setText(titulo_sugerido(self.conteudo.currentText(), nome, self.edificio.folhas,
                                                self.escritorio, self.planta.currentData() or "", self.criterios))
        self._atualizar_ok()

    def _formato_preferido(self) -> None:
        self.formato.setCurrentText(formatos_preferidos(self.conteudo.currentText(), self.criterios)[0])

    def _atualizar_ok(self) -> None:
        ok = bool(self.titulo.text().strip())
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText("" if ok else "A folha precisa de título.")

    def folha(self) -> Folha:
        return Folha(self.titulo.text().strip(), self.conteudo.currentText(), self.formato.currentText(),
                     self.planta.currentData() or "")


class JanelaListaEmissao(QDialog):
    def __init__(self, projeto: Projeto, edificio: Edificio, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaListaEmissao")
        self.setWindowTitle(f"Lista de emissão — {edificio.nome}")
        self.resize(980, 520)
        self.edificio = edificio
        self.criterios = getattr(projeto, "criterios_pranchas", None)
        self.folhas: list[Folha] = copy.deepcopy(edificio.folhas)
        self._original = copy.deepcopy(edificio.folhas)
        self.plantas = {p.id: p.nome for p in edificio.pavimentos}
        self.ordem = {p.id: k for k, p in enumerate(sorted(edificio.pavimentos, key=lambda p: -p.cota))}
        self.hoje = _hoje()
        self._visiveis: list[Folha] = []

        coluna = QVBoxLayout(self)
        topo = QHBoxLayout()
        self.filtro = QComboBox()
        self.filtro.setObjectName("filtroStatusEmissao")
        self.filtro.addItems((TODOS_STATUS, *STATUS_EMISSAO))
        topo.addWidget(QLabel("Status"))
        topo.addWidget(self.filtro)
        topo.addStretch(1)
        coluna.addLayout(topo)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaEmissao")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.tabela.verticalHeader().hide()
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.novo_status = QComboBox()
        self.novo_status.setObjectName("novoStatusEmissao")
        self.novo_status.addItems(STATUS_EMISSAO[:2])     # emitida e atualizar vêm de Emitir e do G11A
        self.botao_status = QPushButton("Trocar status")
        # pedido de 25/11/2026: a fase do projeto em cada folha, trocada nas escolhidas de uma vez; antes de «Liberado
        # para obra», a folha sai com a tarja «PROJETO NÃO LIBERADO PARA EXECUÇÃO!»
        self.nova_fase = QComboBox()
        self.nova_fase.setObjectName("novaFaseEmissao")
        self.nova_fase.addItems(FASES_FOLHA)
        self.nova_fase.setCurrentText(LIBERADO_OBRA)
        self.botao_fase = QPushButton("Trocar fase")
        self.botao_fase.setObjectName("trocarFaseEmissao")
        self.botao_fase.setToolTip("A fase das folhas escolhidas (várias com Ctrl ou Shift). Antes de «Liberado para "
                                   "obra», a folha sai com a tarja «Projeto não liberado para execução».")
        self.botao_emitir = QPushButton("Emitir escolhidas")
        self.botao_atualizar = QPushButton(ROTULO_ATUALIZAR)
        self.botao_atualizar.setObjectName("atualizarFolhas")
        self.botao_atualizar.setToolTip("Folhas a atualizar: revisão seguinte com a descrição dos elementos alterados, "
                                        "aguardando emissão")
        self.botao_emitir.setObjectName("emitirFolhas")
        self.botao_excluir = QPushButton("Excluir folha")
        # pedido de 23/11/2026: abrir a folha escolhida no editor de folhas (fecha a lista, com o que foi alterado)
        self.botao_abrir = QPushButton("Abrir folha")
        self.botao_abrir.setObjectName("abrirFolhaEmissao")
        self.botao_abrir.setToolTip("Abre a folha escolhida no editor de folhas (dois cliques na linha também)")
        self.folha_para_abrir: str | None = None
        botoes.addWidget(self.novo_status)
        botoes.addWidget(self.botao_status)
        botoes.addWidget(self.nova_fase)
        botoes.addWidget(self.botao_fase)
        botoes.addWidget(self.botao_atualizar)
        botoes.addWidget(self.botao_emitir)
        botoes.addStretch(1)
        botoes.addWidget(self.botao_abrir)
        botoes.addWidget(self.botao_excluir)
        coluna.addLayout(botoes)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoEmissao")
        self.resumo.setWordWrap(True)
        pintar(self.resumo, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.resumo)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self.filtro.currentIndexChanged.connect(lambda *_: self._listar())
        self.tabela.itemSelectionChanged.connect(self._atualizar_botoes)
        self.botao_status.clicked.connect(lambda: self.trocar_status(self.novo_status.currentText()))
        self.botao_fase.clicked.connect(lambda: self.trocar_fase(self.nova_fase.currentText()))
        self.botao_emitir.clicked.connect(lambda: self.emitir_escolhidas())
        self.botao_atualizar.clicked.connect(lambda: self.atualizar_escolhidas())
        self.botao_excluir.clicked.connect(self.excluir)
        self.botao_abrir.clicked.connect(self.abrir_escolhida)
        self.tabela.cellDoubleClicked.connect(lambda *_: self.abrir_escolhida())
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._listar()

    # --- dados ---------------------------------------------------------------------------
    def escolhidas(self) -> list[Folha]:
        linhas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()})
        return [self._visiveis[r] for r in linhas if r < len(self._visiveis)]

    def trocar_status(self, status: str) -> None:
        """Só folhas nunca emitidas trocam à mão (em edição ↔ aguardando); a emitida segue a revisão."""
        ignoradas = 0
        for f in self.escolhidas():
            if f.revisao >= 0:
                ignoradas += 1
                continue
            f.status = status
        self._listar(manter=True)
        if ignoradas:
            self.resumo.setText(f"{ignoradas} folha(s) já emitida(s) mantida(s): o status delas vem da emissão "
                                "e das alterações do modelo. " + self.resumo.text())

    def trocar_fase(self, fase: str) -> int:
        """A fase das escolhidas (pedido de 25/11/2026); devolve quantas mudaram. Só «Liberado para obra» gera revisão
        (a folha emitida vai a «Atualizar detalhamento»); as outras fases só mudam a nomenclatura."""
        from estructo.modelo.emissao import trocar_fase
        n = 0
        for f in self.escolhidas():
            if f.fase != fase:
                trocar_fase(f, fase)      # «Liberado para obra» entra como revisão na folha emitida
                n += 1
        self._listar(manter=True)
        return n

    def emitir_escolhidas(self, data: str | None = None) -> None:
        """Emitidas em dia não sobem revisão de novo; as outras vão para a revisão seguinte."""
        from estructo.desenho import folha as fl
        travadas = []
        for f in self.escolhidas():
            if f.status != "Emitida":
                original = next((x for x in self.edificio.folhas if x.id == f.id), f)
                if fl.conflitos_da_folha(self.edificio, original, self.criterios):    # pedido de 25/11/2026
                    travadas.append(f.titulo)
                    continue
                emitir(f, data or self.hoje)
        self._listar(manter=True)
        if travadas:
            self.resumo.setText("Emissão travada (desenho fora da prancha, sobreposto ou no carimbo; abra a folha e "
                                "resolva): " + ", ".join(travadas) + ". " + self.resumo.text())

    def atualizar_escolhidas(self, data: str | None = None) -> None:
        """P.7g (DOC-21): as escolhidas a atualizar ganham a revisão seguinte, com a descrição das alterações."""
        for f in self.escolhidas():
            if f.status == ATUALIZAR:
                atualizar_detalhamento(f, data or self.hoje)
        self._listar(manter=True)

    def excluir(self) -> None:
        for f in self.escolhidas():
            self.folhas.remove(f)
        self._listar()

    def abrir_escolhida(self) -> None:
        """A folha escolhida (uma só) fica para a janela principal abrir; a lista fecha guardando o que mudou."""
        escolhidas = self.escolhidas()
        if len(escolhidas) != 1:
            return
        self.folha_para_abrir = escolhidas[0].id
        self.accept()

    def alterado(self) -> bool:
        return self.folhas != self._original

    # --- tela ----------------------------------------------------------------------------
    def _listar(self, manter: bool = False) -> None:
        anteriores = {f.id for f in self.escolhidas()} if manter else set()
        filtro = self.filtro.currentText()
        visiveis = [f for f in self.folhas if filtro == TODOS_STATUS or f.status == filtro]
        # ordem da lista: plantas de cima para baixo, folhas do edifício no fim
        visiveis.sort(key=lambda f: (self.ordem.get(f.pavimento_id, len(self.ordem)), f.titulo))
        self._visiveis = visiveis
        self.tabela.blockSignals(True)
        self.tabela.clearSelection()
        self.tabela.setRowCount(len(visiveis))
        for r, f in enumerate(visiveis):
            planta = self.plantas.get(f.pavimento_id, "(planta removida)") if f.pavimento_id else "Edifício"
            a_atualizar = f.status == ATUALIZAR
            status = f"● {ROTULO_ATUALIZAR}" if a_atualizar else f.status
            for k, texto in enumerate((f.titulo, planta, f.formato, status, f.rotulo_revisao, f.data_emissao, f.fase)):
                item = QTableWidgetItem(texto)
                if a_atualizar:
                    item.setForeground(QColor(VERMELHO))
                    item.setToolTip(descricao_das_alteracoes(f.alteracoes) or ROTULO_ATUALIZAR)
                self.tabela.setItem(r, k, item)
            if f.id in anteriores:   # selectRow troca a seleção; aqui ela acumula (seleção múltipla)
                self.tabela.selectionModel().select(
                    self.tabela.model().index(r, 0),
                    QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabela.blockSignals(False)
        contagem = contagem_por_status(self.folhas)
        partes = [f"{n} {s.lower()}" for s, n in contagem.items() if n]
        self.resumo.setText(f"{len(self.folhas)} folha(s): " + (", ".join(partes) if partes else "nenhuma")
                            + f". «{ROTULO_ATUALIZAR}» (em vermelho) = emitida e alterada depois.")
        self._atualizar_botoes()

    def _atualizar_botoes(self) -> None:
        tem = bool(self.escolhidas())
        for b in (self.botao_status, self.botao_fase, self.botao_emitir, self.botao_excluir):
            b.setEnabled(tem)
        self.botao_atualizar.setEnabled(any(f.status == ATUALIZAR for f in self.escolhidas()))
        self.botao_abrir.setEnabled(len(self.escolhidas()) == 1)
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado)
        self.barra.motivo.setText("" if alterado else "Nada alterado")

