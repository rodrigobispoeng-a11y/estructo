"""Criar folha e lista de emissão (D.2O.2, pedidos DOC-02 e DOC-13 de 07/11/2026).

Criar folha: conteúdo, planta, formato e título (sugerido a partir do conteúdo e da planta). A folha vai
para a pasta Desenhos da planta e entra na lista de emissão "Em edição".
Lista de emissão: todas as folhas do edifício com planta, formato, status, revisão e data da última
emissão; filtro por status; trocar o status e emitir as escolhidas (revisão seguinte, data de hoje).
A folha emitida que mudou aparece em vermelho, «Atualizar detalhamento» (P.7g), e o botão gera a revisão com a
descrição dos elementos alterados. OK grava numa alteração só.
LF.1 (25/12/2026): a seta ao lado do Nº mostra os elementos de cada folha (`tabela_de_folhas`), recolhidos ao abrir.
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
    ATUALIZAR, CONTEUDOS_FOLHA, FASES_FOLHA, FORMATOS_FOLHA, LIBERADO_OBRA, ROTULO_ATUALIZAR, ROTULO_DESATUALIZADA,
    STATUS_EMISSAO, Folha, atualizar_detalhamento, chave_da_sequencia, contagem_por_status, descricao_das_alteracoes,
    descricao_desatualizada, emitir, formatos_preferidos,
    ordenar_pela_sequencia, rotulo_do_tipo, titulo_sugerido,
)
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.tabela_de_folhas import TabelaDeFolhas
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

# 07/12/2026 (pedido do Eng. Rodrigo: número, nome completo e código claros): «Nº» é o «n/N» do carimbo (a posição na
# lista de emissão) e «Código» o do carimbo e do nome do arquivo; um clique no título da coluna classifica a lista
# SF.1 (Eng. Rodrigo, 19/12/2026): «Desenho» diz se os desenhos da folha estão em dia com o modelo (⚠ Desatualizada)
COLUNAS = ("Nº", "Código", "Folha", "Tipo", "Planta", "Formato", "Status", "Revisão", "Emitida em", "Fase", "Desenho")
COL_NUMERO = 0
TODOS_TIPOS = "Todos os tipos"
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
        # 07/12/2026: o A0 estendido só aparece nas plantas de fôrmas
        from estructo.modelo.emissao import formatos_do_conteudo
        self.formato.blockSignals(True)
        self.formato.clear()
        self.formato.addItems(formatos_do_conteudo(self.conteudo.currentText()))
        self.formato.blockSignals(False)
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
        self.projeto, self.edificio = projeto, edificio      # 07/12/2026: a obra entra no código da folha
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
        # 07/12/2026: filtro pelo tipo da folha (plantas de fôrmas, armadura de pilares…)
        self.filtro_tipo = QComboBox()
        self.filtro_tipo.setObjectName("filtroTipoEmissao")
        self.filtro_tipo.addItems((TODOS_TIPOS, *dict.fromkeys(rotulo_do_tipo(f.conteudo)
                                                               for f in ordenar_pela_sequencia(self.folhas,
                                                                                               edificio.pavimentos))))
        topo.addWidget(QLabel("Tipo"))
        topo.addWidget(self.filtro_tipo)
        topo.addStretch(1)
        # 07/12/2026: a numeração (o «n/N» e o código) pela sequência do projeto: perspectivas, locação, fundações,
        # pilares, cada pavimento de baixo para cima (fôrmas, vigas, lajes, protendidas), cortes
        self.botao_sequencia = QPushButton("Numerar pela sequência do projeto")
        self.botao_sequencia.setObjectName("numerarSequenciaEmissao")
        self.botao_sequencia.setToolTip(
            "Renumera as folhas: perspectivas, locação, fundações, pilares, cada pavimento de baixo para cima (fôrmas, "
            "vigas, lajes, lajes protendidas) e os cortes. Muda o número e o código das folhas já emitidas.")
        topo.addWidget(self.botao_sequencia)
        coluna.addLayout(topo)
        self.tabela = TabelaDeFolhas(0, len(COLUNAS), edificio)
        topo.insertWidget(topo.count() - 1, self.tabela.botao_todas)
        self.tabela.setObjectName("tabelaEmissao")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.tabela.verticalHeader().hide()
        # 07/12/2026: um clique no título da coluna classifica a lista por ela (de novo, inverte); só a vista: a
        # numeração das folhas não muda
        self._ordenacao = (COL_NUMERO, False)
        cabecalho = self.tabela.horizontalHeader()
        cabecalho.setSectionsClickable(True)
        cabecalho.setSortIndicatorShown(True)
        cabecalho.setSortIndicator(COL_NUMERO, Qt.SortOrder.AscendingOrder)
        cabecalho.sectionClicked.connect(self.classificar)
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
        # SF.2 (fila do SF.1, Eng. Rodrigo 19/12/2026): «Atualizar folhas» refaz os desenhos das folhas desatualizadas
        # (as escolhidas; sem escolha, todas) pelo modelo de agora, sem sair da lista. `atualizar_desenhos(ids) ->
        # títulos em dia` é da janela principal (a mesma conta do «Atualizar folha» da folha aberta); sem ela, oculto
        self.atualizar_desenhos = None
        self.botao_atualizar_desenhos = QPushButton("Atualizar folhas")
        self.botao_atualizar_desenhos.setObjectName("atualizarDesenhosEmissao")
        self.botao_atualizar_desenhos.setVisible(False)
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
        botoes.addWidget(self.botao_atualizar_desenhos)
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
        self.filtro_tipo.currentIndexChanged.connect(lambda *_: self._listar())
        self.botao_sequencia.clicked.connect(self.numerar_pela_sequencia)
        self.tabela.itemSelectionChanged.connect(self._atualizar_botoes)
        self.botao_status.clicked.connect(lambda: self.trocar_status(self.novo_status.currentText()))
        self.botao_fase.clicked.connect(lambda: self.trocar_fase(self.nova_fase.currentText()))
        self.botao_emitir.clicked.connect(lambda: self.emitir_escolhidas())
        self.botao_atualizar.clicked.connect(lambda: self.atualizar_escolhidas())
        self.botao_atualizar_desenhos.clicked.connect(lambda: self.atualizar_folhas_desatualizadas())
        self.botao_excluir.clicked.connect(self.excluir)
        self.botao_abrir.clicked.connect(self.abrir_escolhida)
        self.tabela.cellDoubleClicked.connect(lambda *_: self.abrir_escolhida())
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._listar()

    # --- dados ---------------------------------------------------------------------------
    def escolhidas(self) -> list[Folha]:
        linhas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()})
        visiveis = {f.id: f for f in self._visiveis}
        ids = [self.tabela.folha_da_linha(r) for r in linhas]       # LF.1: as linhas dos elementos não são folhas
        return [visiveis[i] for i in ids if i in visiveis]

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

    def a_atualizar_desenho(self) -> list[Folha]:
        """SF.2: as desatualizadas escolhidas; sem nenhuma escolhida desatualizada, todas as desatualizadas da lista."""
        escolhidas = [f for f in self.escolhidas() if f.desatualizada]
        return escolhidas or [f for f in self.folhas if f.desatualizada]

    def definir_atualizar_desenhos(self, funcao) -> None:
        self.atualizar_desenhos = funcao
        self.botao_atualizar_desenhos.setVisible(funcao is not None)
        self._atualizar_botoes()

    def atualizar_folhas_desatualizadas(self) -> list[str]:
        """SF.2: refaz os desenhos das folhas a atualizar (`a_atualizar_desenho`) no edifício e traz para a lista o
        que a atualização mudou em cada uma (desenhos e marca), sem perder o que foi editado na lista antes (status,
        fase, numeração): a cópia de cada folha recebe só os campos que mudaram no edifício. Devolve os títulos em dia."""
        import dataclasses
        folhas = self.a_atualizar_desenho()
        if self.atualizar_desenhos is None or not folhas:
            return []
        ids = [f.id for f in folhas]
        antes = {f.id: copy.deepcopy(f) for f in self.edificio.folhas if f.id in ids}
        em_dia = list(self.atualizar_desenhos(ids) or [])
        self.tabela.elementos.esquecer()             # LF.1: os desenhos das folhas mudaram
        depois = {f.id: f for f in self.edificio.folhas if f.id in antes}
        for lista in (self.folhas, self._original):
            for f in lista:
                a, d = antes.get(f.id), depois.get(f.id)
                if a is None or d is None:
                    continue
                for campo in dataclasses.fields(f):
                    novo = getattr(d, campo.name)
                    if getattr(a, campo.name) != novo:
                        setattr(f, campo.name, copy.deepcopy(novo))
        self._listar(manter=True)
        restam = [f.titulo for f in folhas if f.desatualizada]
        texto = f"{len(em_dia)} folha(s) atualizada(s)"
        if restam:
            texto += ("; continuam desatualizadas (processe o edifício para refazer os detalhes, ou confira a folha): "
                      + ", ".join(restam))
        self.resumo.setText(texto + ". " + self.resumo.text())
        return em_dia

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
    def classificar(self, coluna: int) -> None:
        """Classifica a lista pela coluna (de novo na mesma, inverte). Só a ordem da vista."""
        atual, inversa = self._ordenacao
        self._ordenacao = (coluna, not inversa if coluna == atual else False)
        self.tabela.horizontalHeader().setSortIndicator(
            coluna, Qt.SortOrder.DescendingOrder if self._ordenacao[1] else Qt.SortOrder.AscendingOrder)
        self._listar(manter=True)

    def numerar_pela_sequencia(self) -> None:
        """A lista de emissão (e com ela o «n/N» e o código de cada folha) na sequência padrão do projeto."""
        antes = [f.id for f in self.folhas]
        self.folhas = ordenar_pela_sequencia(self.folhas, self.edificio.pavimentos)
        self._ordenacao = (COL_NUMERO, False)
        self.tabela.horizontalHeader().setSortIndicator(COL_NUMERO, Qt.SortOrder.AscendingOrder)
        self._listar(manter=True)
        mudou = sum(a != f.id for a, f in zip(antes, self.folhas))
        self.resumo.setText((f"{mudou} folha(s) mudaram de número. " if mudou else "A numeração já seguia a "
                             "sequência do projeto. ") + self.resumo.text())

    def _chave(self, coluna: int, f: Folha, k: int, codigo: str):
        from estructo.desenho.montagem import chave_natural
        if coluna == 1:
            return chave_natural(codigo)
        if coluna == 2:
            return chave_natural(f.titulo)
        if coluna == 3:          # o tipo na ordem da sequência do projeto
            return (chave_da_sequencia(f, self.edificio.pavimentos)[0::2], k)
        if coluna == 4:
            return (self.ordem.get(f.pavimento_id, len(self.ordem)), k)
        if coluna == 6:
            return (STATUS_EMISSAO.index(f.status) if f.status in STATUS_EMISSAO else len(STATUS_EMISSAO), k)
        nome = COLUNAS[coluna] if 0 <= coluna < len(COLUNAS) else ""
        if nome == "Desenho":    # SF.1: as desatualizadas primeiro
            return (not f.desatualizada, k)
        if nome == "Fase":
            return (FASES_FOLHA.index(f.fase) if f.fase in FASES_FOLHA else len(FASES_FOLHA), k)
        if nome == "Emitida em":          # dd/mm/aaaa
            d = (f.data_emissao or "").split("/")
            return (tuple(reversed(d)) if len(d) == 3 else ("",), k)
        if nome in ("Formato", "Revisão"):
            return (chave_natural(f.formato if nome == "Formato" else f.rotulo_revisao), k)
        return k

    def _listar(self, manter: bool = False) -> None:
        from estructo.desenho.carimbo import codigo_da_folha, numero_da_folha
        anteriores = {f.id for f in self.escolhidas()} if manter else set()
        filtro = self.filtro.currentText()
        tipo = self.filtro_tipo.currentText()
        numeros = {f.id: k for k, f in enumerate(self.folhas, 1)}
        codigos = {f.id: codigo_da_folha(self.edificio, f, self.criterios, self.folhas, projeto=getattr(self, "projeto", None)) if self.criterios else ""
                   for f in self.folhas}
        visiveis = [f for f in self.folhas if (filtro == TODOS_STATUS or f.status == filtro)
                    and (tipo == TODOS_TIPOS or rotulo_do_tipo(f.conteudo) == tipo)]
        coluna, inversa = self._ordenacao
        visiveis.sort(key=lambda f: self._chave(coluna, f, numeros[f.id], codigos[f.id]), reverse=inversa)
        self._visiveis = visiveis
        self.tabela.blockSignals(True)
        self.tabela.clearSelection()
        rolagem = self.tabela.verticalScrollBar().value()
        self.tabela.recomecar(len(visiveis))
        for r, f in enumerate(visiveis):
            planta = self.plantas.get(f.pavimento_id, "(planta removida)") if f.pavimento_id else "Edifício"
            a_atualizar = f.status == ATUALIZAR
            status = f"● {ROTULO_ATUALIZAR}" if a_atualizar else f.status
            n, total = numero_da_folha(self.edificio, f, self.folhas)
            desenho = f"⚠ {ROTULO_DESATUALIZADA}" if f.desatualizada else "✓ Em dia"
            for k, texto in enumerate((f"{n:02d}/{total:02d}", codigos[f.id], f.titulo, rotulo_do_tipo(f.conteudo),
                                       planta, f.formato, status, f.rotulo_revisao, f.data_emissao, f.fase, desenho)):
                item = QTableWidgetItem(texto)
                if a_atualizar:
                    item.setForeground(QColor(VERMELHO))
                    item.setToolTip(descricao_das_alteracoes(f.alteracoes) or ROTULO_ATUALIZAR)
                if COLUNAS[k] == "Desenho":
                    if f.desatualizada:      # SF.1: âmbar (aviso), com o que mudou; o vermelho é da revisão
                        item.setForeground(QColor(CORES.ambar))
                        item.setToolTip("Mudou depois que a folha foi montada: " + descricao_desatualizada(f)
                                        + ".\nAtualize pelo «Gerar detalhamento» ou, na folha aberta, «Atualizar folha».")
                    else:
                        item.setToolTip("Os desenhos da folha estão em dia com o modelo")
                self.tabela.setItem(r, k, item)
            self.tabela.por_folha(r, f)
            if f.id in anteriores:   # selectRow troca a seleção; aqui ela acumula (seleção múltipla)
                self.tabela.selectionModel().select(
                    self.tabela.model().index(r, 0),
                    QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
        self.tabela.resizeColumnsToContents()
        # 07/12/2026 (Eng. Rodrigo: «aumente a largura da coluna código»): o código com folga dos dois lados
        col = COLUNAS.index("Código")
        self.tabela.setColumnWidth(col, self.tabela.columnWidth(col) + 40)
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabela.concluir()
        self.tabela.verticalScrollBar().setValue(rolagem)
        self.tabela.blockSignals(False)
        contagem = contagem_por_status(self.folhas)
        partes = [f"{n} {s.lower()}" for s, n in contagem.items() if n]
        self.resumo.setText(f"{len(self.folhas)} folha(s): " + (", ".join(partes) if partes else "nenhuma")
                            + f". «{ROTULO_ATUALIZAR}» (em vermelho) = emitida e alterada depois."
                            + (f" ⚠ {sum(bool(f.desatualizada) for f in self.folhas)} com o desenho desatualizado."
                               if any(f.desatualizada for f in self.folhas) else ""))
        self._atualizar_botoes()

    def _atualizar_botoes(self) -> None:
        tem = bool(self.escolhidas())
        for b in (self.botao_status, self.botao_fase, self.botao_emitir, self.botao_excluir):
            b.setEnabled(tem)
        self.botao_atualizar.setEnabled(any(f.status == ATUALIZAR for f in self.escolhidas()))
        self.botao_abrir.setEnabled(len(self.escolhidas()) == 1)
        a_atualizar = self.a_atualizar_desenho()
        self.botao_atualizar_desenhos.setEnabled(bool(a_atualizar))
        self.botao_atualizar_desenhos.setToolTip(
            (f"Refaz os desenhos de {len(a_atualizar)} folha(s) desatualizada(s) "
             + ("escolhida(s)" if any(f.desatualizada for f in self.escolhidas()) else "(todas da lista)")
             + " pelo modelo de agora, sem mexer na disposição da folha")
            if a_atualizar else "Nenhuma folha com o desenho desatualizado")
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado)
        self.barra.motivo.setText("" if alterado else "Nada alterado")

