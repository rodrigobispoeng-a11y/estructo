"""AS.8: «Listas e lotes» — as peças de aço da obra numa tabela, para buscar por propriedade, pesar com o centro de gravidade, pôr em lote e fase
e gravar a lista de material em planilha. A janela não toca no modelo: entrega a diferença ao `executor` de quem abriu."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QEvent, QItemSelection, QItemSelectionModel, QModelIndex, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMenu,
    QPushButton,
    QTableView,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nu
from estructo.aplicacoes import cores_aco as ca
from estructo.aplicacoes import listas_aco as li
from estructo.aplicacoes import planilha_aco as pl
from estructo.modelo import comandos as cm
from estructo.modelo import lotes_aco as la
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoEscolha
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

OBRA, LISTA, ESCOLHIDAS = "Obra inteira", "Peças da lista", "Peças escolhidas"
TODAS_AS_PECAS, NAO_SALVA = "Todas as peças", "Busca não salva"
COLUNAS = (("Marca", lambda p: p.marca, lambda p: nu.ordem_da_marca(p.marca)), ("Peça", lambda p: p.funcao, None), ("Nome", lambda p: p.nome, None),
           ("Perfil ou chapa", lambda p: p.perfil, None), ("Comprimento (mm)", lambda p: formatar_numero(p.comprimento, 0) + ("*" if p.de_eixo else ""), lambda p: p.comprimento),
           ("Peso (kg)", lambda p: formatar_numero(p.peso, 1), lambda p: p.peso), ("Pavimento", lambda p: p.pavimento, None),
           ("Lote", lambda p: p.lote, None), ("Fase", lambda p: p.fase, None))
LARGURAS = (80, 130, 90, 190, 135, 95, 130, 110, 110)
NUMERICAS = (4, 5)


class TabelaDasPecas(QAbstractTableModel):
    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.pecas: list[li.Peca] = []
        self.coluna, self.sentido = 0, Qt.SortOrder.AscendingOrder

    def rowCount(self, pai=QModelIndex()) -> int:  # noqa: B008, N802
        return 0 if pai.isValid() else len(self.pecas)

    def columnCount(self, pai=QModelIndex()) -> int:  # noqa: B008, N802
        return 0 if pai.isValid() else len(COLUNAS)

    def data(self, indice, papel=Qt.ItemDataRole.DisplayRole):
        if papel in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return COLUNAS[indice.column()][1](self.pecas[indice.row()])
        if papel == Qt.ItemDataRole.TextAlignmentRole and indice.column() in NUMERICAS:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        return None

    def headerData(self, secao, orientacao, papel=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        return COLUNAS[secao][0] if orientacao == Qt.Orientation.Horizontal and papel == Qt.ItemDataRole.DisplayRole else None

    def por(self, pecas) -> None:
        self.beginResetModel()
        self.pecas = list(pecas)
        self._ordenar()
        self.endResetModel()

    def _ordenar(self) -> None:
        _t, ler, chave = COLUNAS[self.coluna]
        self.pecas.sort(key=chave or (lambda p: li.ordem(ler(p))), reverse=self.sentido == Qt.SortOrder.DescendingOrder)


class LinhaDaCondicao(QWidget):
    mudou = Signal()
    sair = Signal(object)

    def __init__(self, condicao: la.CondicaoDeBusca, valores: Callable[[str], list[str]], pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.valores = valores
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        self.campo = CampoEscolha([(c, c) for c in la.CAMPOS], condicao.campo)
        self.campo.setObjectName("buscaCampo")
        self.operador = CampoEscolha([], None)
        self.operador.setObjectName("buscaOperador")
        self.valor = QComboBox(editable=True, objectName="buscaValor")
        self.valor.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.valor.setMinimumWidth(220)
        tirar = QToolButton(text="×", toolTip="Tira esta condição", autoRaise=True)
        for w, estica in ((self.campo, 0), (self.operador, 0), (self.valor, 1), (tirar, 0)):
            linha.addWidget(w, estica)
        self._do_campo(condicao)
        self.campo.escolhaAlterada.connect(lambda _v: self._trocou_o_campo())
        self.operador.escolhaAlterada.connect(lambda _v: self.mudou.emit())
        self.valor.currentTextChanged.connect(lambda _t: self.mudou.emit())
        tirar.clicked.connect(lambda *_: self.sair.emit(self))

    def _do_campo(self, c: la.CondicaoDeBusca) -> None:
        operadores = la.OPERADORES[la.CAMPOS[c.campo]]
        self.operador.trocar_opcoes([(o, o) for o in operadores], c.operador if c.operador in operadores else operadores[0])
        self.valor.blockSignals(True)
        self.valor.clear()
        self.valor.addItems(self.valores(c.campo))
        self.valor.setCurrentIndex(-1)
        self.valor.setEditText(c.valor)
        self.valor.lineEdit().setPlaceholderText("número" if la.CAMPOS[c.campo] == la.NUMERO else "vazio" if c.campo in ("Lote", "Fase") else "")
        self.valor.blockSignals(False)

    def _trocou_o_campo(self) -> None:
        self._do_campo(la.CondicaoDeBusca(self.campo.valor(), self.operador.valor(), ""))
        self.mudou.emit()

    def condicao(self) -> la.CondicaoDeBusca:
        return la.CondicaoDeBusca(self.campo.valor(), self.operador.valor(), self.valor.currentText().strip())


class JanelaListasDoAco(QDialog):
    pecasEscolhidas = Signal(object)                 # ids do modelo das linhas escolhidas
    centroPedido = Signal(object, object)            # (ponto em m, ids): mostrar no 3D
    coresPedidas = Signal(str)                       # AS.8b: o 3D na cor do lote ou da fase; vazio volta ao normal

    def __init__(self, projeto, edificio, executor: Callable, pai: QWidget | None = None, selecao=()) -> None:
        """`selecao`: os elementos escolhidos no modelo; a lista já abre com as peças deles marcadas."""
        super().__init__(pai)
        self.setObjectName("janelaListasDoAco")
        self.setWindowTitle(f"Listas e lotes: {edificio.nome}")
        self.resize(1160, 720)
        self.projeto, self.edificio, self.executor = projeto, edificio, executor
        self.versao: Callable = lambda: None
        self._lida = None
        self.todas: list[li.Peca] = []
        self.f: fb.Fabricacao | None = None
        self.condicoes: list[LinhaDaCondicao] = []
        coluna = QVBoxLayout(self)
        coluna.setSpacing(8)
        coluna.addLayout(self._montar_busca())
        self.tabela = QTableView(alternatingRowColors=True, objectName="pecasDeAco")
        self.modelo = TabelaDasPecas(self)
        t = self.tabela
        t.setModel(self.modelo)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        t.verticalHeader().hide()
        t.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        t.setWordWrap(False)
        for c, w in enumerate(LARGURAS):
            t.setColumnWidth(c, w)
        cabeca = t.horizontalHeader()
        cabeca.setStretchLastSection(True)
        cabeca.setSortIndicatorShown(True)
        cabeca.setSortIndicator(0, Qt.SortOrder.AscendingOrder)
        cabeca.setSectionsClickable(True)
        cabeca.sortIndicatorChanged.connect(self._ordenar)
        t.selectionModel().selectionChanged.connect(lambda *_: self._escolheu())
        coluna.addWidget(t, 1)
        coluna.addLayout(self._montar_lote())
        self.pesagem = QLabel(objectName="pesagemDasPecas", textInteractionFlags=Qt.TextInteractionFlag.TextSelectableByMouse, wordWrap=True)
        self.pesagem.setStyleSheet("font-weight:600;")
        coluna.addWidget(self.pesagem)
        self.aviso = QLabel(wordWrap=True, openExternalLinks=False)
        self.aviso.linkActivated.connect(lambda u: QDesktopServices.openUrl(QUrl(u)))
        pintar(self.aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.aviso)
        rodape = QHBoxLayout()
        self.botao_3d = QPushButton("Mostrar no 3D", toolTip="Abre as peças escolhidas na vista de trabalho em 3D, com o centro de gravidade delas")
        self.botao_3d.clicked.connect(lambda *_: self.mostrar_no_3d())
        self.botao_cores = QPushButton("Colorir no 3D", toolTip="Pinta cada peça de aço com a cor do lote ou da fase dela")
        cores = QMenu(self.botao_cores)
        self.das_cores = {c: cores.addAction(texto, lambda c=c: self.coresPedidas.emit(c))
                          for c, texto in ((ca.LOTE, "Por lote"), (ca.FASE, "Por fase"), ("", "Cores normais"))}
        self.botao_cores.setMenu(cores)
        self.botao_planilha = QPushButton("Gravar planilha…", toolTip="Lista de material para o Excel: peças, corte dos perfis, chapas e parafusos")
        menu = QMenu(self.botao_planilha)
        self.do_escopo = {}
        for escopo in (OBRA, LISTA, ESCOLHIDAS):
            self.do_escopo[escopo] = menu.addAction(escopo, lambda e=escopo: self.gravar(e))
        self.botao_planilha.setMenu(menu)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        rodape.addWidget(self.botao_3d)
        rodape.addWidget(self.botao_cores)
        rodape.addWidget(self.botao_planilha)
        rodape.addStretch(1)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        pintar(self, lambda: f"QPushButton:disabled {{ color:{CORES.texto_desabilitado}; }}")
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)                          # Enter no valor da busca não aperta botão
        self.recarregar()
        self.escolher(selecao)

    # -- montagem
    def _montar_busca(self) -> QVBoxLayout:
        self.salvas = QComboBox(objectName="buscasSalvas", toolTip="As buscas salvas neste projeto")
        self.salvas.setMinimumWidth(220)
        self.salvas.activated.connect(lambda k: self.abrir_busca(self.salvas.itemData(k)))
        self.junta = CampoEscolha([("Cumprem todas as condições", True), ("Cumprem uma das condições", False)], True)
        self.junta.escolhaAlterada.connect(lambda _v: self._mudou_a_busca())
        self.botao_condicao = QPushButton("Adicionar condição")
        self.botao_condicao.clicked.connect(lambda *_: self.adicionar())
        self.botao_salvar = QPushButton("Salvar busca…", toolTip="Guarda a busca no projeto, com nome")
        self.botao_salvar.clicked.connect(lambda *_: self.salvar())
        self.botao_apagar = QPushButton("Apagar busca")
        self.botao_apagar.clicked.connect(lambda *_: self.apagar())
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Busca:"))
        for w in (self.salvas, self.junta, self.botao_condicao, self.botao_salvar, self.botao_apagar):
            linha.addWidget(w)
        linha.addStretch(1)
        self.contagem = QLabel(objectName="contagemDasPecas")
        linha.addWidget(self.contagem)
        coluna = QVBoxLayout()
        coluna.addLayout(linha)
        self.lugar_das_condicoes = QVBoxLayout()
        self.lugar_das_condicoes.setSpacing(4)
        coluna.addLayout(self.lugar_das_condicoes)
        return coluna

    def _montar_lote(self) -> QHBoxLayout:
        linha = QHBoxLayout()
        self.campos = {}
        for campo, texto, dica in (("lote", "Lote:", "O que a fábrica entrega junto. Vazio tira as peças do lote."),
                                   ("fase", "Fase:", "A etapa da montagem. Vazio tira as peças da fase.")):
            caixa = QComboBox(editable=True, objectName=f"campo_{campo}", toolTip=dica)
            caixa.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            caixa.setCompleter(None)                         # senão «Lote 1» vira o «Lote 10» que já existe
            caixa.setMinimumWidth(150)
            caixa.lineEdit().setMaxLength(la.TAMANHO)
            botao = QPushButton(f"Definir {campo}", objectName=f"definir_{campo}", toolTip=dica)
            botao.clicked.connect(lambda _=False, c=campo: self.definir(c))
            caixa.lineEdit().returnPressed.connect(botao.click)
            self.campos[campo] = (caixa, botao)
            linha.addWidget(QLabel(texto))
            linha.addWidget(caixa)
            linha.addWidget(botao)
            linha.addSpacing(16)
        linha.addStretch(1)
        return linha

    # -- o modelo
    def changeEvent(self, evento) -> None:  # noqa: N802
        """De volta a esta janela, a lista é a do modelo de agora."""
        super().changeEvent(evento)
        if evento.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and self.versao() != self._lida:
            self.recarregar()

    def acompanhar(self, versao: Callable) -> None:
        self.versao, self._lida = versao, versao()

    def _em_dia(self) -> None:
        """O modelo pode mudar com esta janela na frente (a IA, por exemplo): relê antes de usar a lista."""
        if self.versao() != self._lida:
            self.recarregar()

    def recarregar(self) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self._lida = self.versao()
            self.f = fb.fabricacao(self.edificio, self.projeto.criterios)
            self.todas = li.pecas(self.edificio, self.projeto.criterios, self.f)
        finally:
            QApplication.restoreOverrideCursor()
        self.fora = li.sem_peca(self.edificio, self.todas)
        self._lotes_de_agora()
        self._listar_salvas()
        self._filtrar()

    def _lotes_de_agora(self) -> None:
        for campo, (caixa, _b) in self.campos.items():
            texto = caixa.currentText()
            caixa.clear()
            caixa.addItems(li.valores(self.todas, campo.capitalize()))
            caixa.setCurrentIndex(-1)
            caixa.setEditText(texto)
            self.das_cores[campo].setEnabled(ca.ha(self.edificio, campo))

    def _executar(self, fazer) -> bool:
        try:
            feito = self.executor(fazer())
        except cm.ComandoRecusado as recusa:
            self.aviso.setText(str(recusa)[:1].upper() + str(recusa)[1:] + ".")
            return False
        if feito:
            self.aviso.setText(self._aviso_de_fora())
            self._lida = self.versao()                       # o lote e a busca não mudam a fabricação
        return bool(feito)

    # -- a busca
    def busca(self) -> la.BuscaSalva:
        return la.BuscaSalva("", [x.condicao() for x in self.condicoes], bool(self.junta.valor()))

    def adicionar(self, condicao: la.CondicaoDeBusca | None = None) -> LinhaDaCondicao:
        x = LinhaDaCondicao(condicao or la.CondicaoDeBusca(), lambda campo: li.valores(self.todas, campo), self)
        x.mudou.connect(self._mudou_a_busca)
        x.sair.connect(self.tirar)
        self.condicoes.append(x)
        self.lugar_das_condicoes.addWidget(x)
        if condicao is None:
            self._mudou_a_busca()
            x.valor.setFocus()
        return x

    def tirar(self, x: LinhaDaCondicao) -> None:
        self._soltar(x)
        self._mudou_a_busca()

    def _soltar(self, x: LinhaDaCondicao) -> None:
        self.condicoes.remove(x)
        self.lugar_das_condicoes.removeWidget(x)
        x.hide()
        x.deleteLater()

    def _listar_salvas(self, atual: str | None = None) -> None:
        """`atual`: a busca a deixar escolhida; None mantém a que está."""
        o = la.da(self.edificio)
        atual = self.salvas.currentData() if atual is None else atual
        self.salvas.clear()
        self.salvas.addItem(TODAS_AS_PECAS, "")
        for b in sorted(o.buscas if o else (), key=lambda b: li.ordem(b.nome)):
            self.salvas.addItem(b.nome, b.nome)
        self._marcar_salva(atual or "")

    def _marcar_salva(self, nome: str) -> None:
        k = self.salvas.findData(nome) if nome or not self.condicoes else -1
        self.salvas.setPlaceholderText(NAO_SALVA)
        self.salvas.setCurrentIndex(k)
        self.botao_apagar.setEnabled(bool(nome) and k > 0)

    def abrir_busca(self, nome: str) -> None:
        """A busca salva com este nome; "" mostra todas as peças."""
        o = la.da(self.edificio)
        b = next((b for b in o.buscas if b.nome == nome), None) if o else None
        for x in list(self.condicoes):
            self._soltar(x)
        self.junta.definir_valor(b.todas if b else True)
        for c in b.condicoes if b else ():
            self.adicionar(c)
        self._marcar_salva(b.nome if b else "")
        self._filtrar()
        if b:
            self.tabela.selectAll()

    def _mudou_a_busca(self) -> None:
        self._marcar_salva("")
        self._filtrar()

    def _filtrar(self) -> None:
        guardadas = {p.chave for p in self.escolhidas()}
        busca = self.busca()
        problema = la.problema_da_busca(busca) if busca.condicoes else ""
        pecas = self.todas if problema or not busca.condicoes else li.buscar(self.todas, busca)
        self.modelo.por(pecas)
        self.contagem.setText(f"{len(pecas)} de {len(self.todas)} peças" if len(pecas) != len(self.todas) else f"{len(pecas)} peças")
        self.aviso.setText(f"{problema[:1].upper()}{problema[1:]}: a lista mostra todas as peças." if problema else
                           self._aviso_de_fora() if self.todas else "O edifício não tem peças de aço para listar.")
        self.junta.setVisible(len(self.condicoes) > 1)
        self.botao_salvar.setEnabled(bool(busca.condicoes) and not problema)
        self._marcar(lambda p: p.chave and p.chave in guardadas)

    def _aviso_de_fora(self) -> str:
        n = len(self.fora)
        nomes = ", ".join(self.fora[:8]) + (f" e mais {n - 8}" if n > 8 else "")
        return f"Fora da lista e do peso, sem detalhe de fabricação: {nomes}." if n else ""

    def pedir_nome(self, nome: str) -> str | None:
        """Gancho dos testes."""
        texto, ok = QInputDialog.getText(self, "Salvar busca", "Nome da busca:", text=nome)
        return texto.strip() if ok and texto.strip() else None

    def salvar(self) -> bool:
        busca = self.busca()
        self._em_dia()
        nome = self.pedir_nome(self.salvas.currentData() or "")
        if not nome:
            return False
        busca.nome = nome
        if not self._executar(lambda: la.salvar_busca(self.edificio, busca)):
            return False
        self._listar_salvas(" ".join(nome.split()))
        return True

    def apagar(self) -> bool:
        self._em_dia()
        nome = self.salvas.currentData()
        if not nome or not self._executar(lambda: la.apagar_busca(self.edificio, nome)):
            return False
        self._listar_salvas("")
        self.abrir_busca("")
        return True

    # -- a seleção
    def _ordenar(self, coluna: int, sentido) -> None:
        guardadas = {id(p) for p in self.escolhidas()}
        self.modelo.coluna, self.modelo.sentido = coluna, sentido
        self.modelo.por(self.modelo.pecas)
        self._marcar(lambda p: id(p) in guardadas)

    def _marcar(self, quer) -> None:
        """Escolhe as linhas, sem avisar a janela do modelo."""
        s, m = QItemSelection(), self.modelo
        for r, p in enumerate(m.pecas):
            if quer(p):
                s.select(m.index(r, 0), m.index(r, len(COLUNAS) - 1))
        modelo = self.tabela.selectionModel()
        modelo.blockSignals(True)
        modelo.select(s, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        modelo.blockSignals(False)
        if not s.isEmpty():
            self.tabela.scrollTo(s.indexes()[0])
        self.tabela.viewport().update()
        self._escolheu(avisar=False)

    def escolher(self, ids) -> None:
        """Marca as peças que levam estes elementos do modelo."""
        ids = set(ids)
        self._marcar(lambda p: not ids.isdisjoint(p.ids))

    def escolhidas(self) -> list[li.Peca]:
        return [self.modelo.pecas[i.row()] for i in self.tabela.selectionModel().selectedRows()]

    def _escolheu(self, avisar: bool = True) -> None:
        xs = self.escolhidas()
        conta = li.pesar(xs or self.modelo.pecas)
        quais = (f"{len(xs)} peça{'s' if len(xs) > 1 else ''} escolhida{'s' if len(xs) > 1 else ''}" if xs else "Todas da lista") + ": "
        texto = f"{quais}{formatar_numero(conta.peso, 1)} kg" + (f" ({formatar_numero(conta.peso / 1000, 2)} t)" if conta.peso >= 1000 else "")
        if conta.centro is not None:
            texto += ". Centro de gravidade: " + ", ".join(f"{e} {formatar_numero(v, 3)}" for e, v in zip("xyz", conta.centro)) + " m"
        elif conta.quantidade:
            texto += ". Sem centro de gravidade: há chapa do arquivo IFC sem o lugar guardado"
        self.pesagem.setText(texto if conta.quantidade else "")
        self.centro = conta.centro
        for _caixa, botao in self.campos.values():
            botao.setEnabled(bool(xs))
        self.botao_3d.setEnabled(bool(xs) and conta.centro is not None)
        self.do_escopo[OBRA].setEnabled(bool(self.todas))
        self.do_escopo[LISTA].setEnabled(0 < len(self.modelo.pecas) < len(self.todas))
        self.do_escopo[ESCOLHIDAS].setEnabled(bool(xs))
        if avisar:
            self.pecasEscolhidas.emit(tuple(dict.fromkeys(i for p in xs for i in p.ids)))

    def mostrar_no_3d(self) -> None:
        self._em_dia()
        if self.centro is not None:
            self.centroPedido.emit(self.centro, tuple(dict.fromkeys(i for p in self.escolhidas() for i in p.ids)))

    # -- lote, fase e planilha
    def definir(self, campo: str) -> bool:
        self._em_dia()
        xs, texto = self.escolhidas(), self.campos[campo][0].currentText()
        if not xs or not self._executar(lambda: li.definir(self.edificio, xs, self.todas, **{campo: texto})):
            return False
        guardadas = {p.chave for p in xs}
        self.todas = li.com_lotes(self.edificio, self.todas)
        self._lotes_de_agora()
        self._filtrar()
        self._marcar(lambda p: p.chave in guardadas)
        return True

    def _escopo(self, escopo: str) -> str:
        """Como o cabeçalho da planilha diz o que ela tem."""
        if escopo == OBRA:
            return ""
        if escopo == LISTA and self.salvas.currentData():
            return self.salvas.currentData()
        return "Peças escolhidas" if escopo == ESCOLHIDAS else "Parte das peças"

    def pedir_caminho(self, nome: str) -> str:
        """Gancho dos testes."""
        w, pasta = self.parentWidget(), Path()
        while w is not None:
            if caminho := getattr(w, "caminho_projeto", None):
                pasta = Path(caminho).parent
                break
            w = w.parentWidget()
        return QFileDialog.getSaveFileName(self, "Gravar lista de material", str(pasta / nome), "Planilha do Excel (*.xlsx)")[0]

    def gravar(self, escopo: str = OBRA) -> Path | None:
        self._em_dia()
        pecas = {OBRA: self.todas, LISTA: self.modelo.pecas}.get(escopo) if escopo != ESCOLHIDAS else self.escolhidas()
        if not pecas:
            return None
        rotulo = self._escopo(escopo)
        nome = " - ".join(t for t in ("Lista de material", self.edificio.nome, rotulo) if t)
        caminho = self.pedir_caminho("".join("_" if c in '<>:"/\\|?*' else c for c in nome) + pl.EXTENSAO)
        if not caminho:
            return None
        try:
            destino = pl.gravar(self.edificio, self.f, pecas, caminho, self.projeto.obra.nome, rotulo, self.todas)
        except OSError as erro:
            self.aviso.setText(f"Não foi possível gravar «{Path(caminho).name}»: {erro.strerror or erro}. Se ela está aberta no Excel, feche e tente de novo.")
            return None
        self.aviso.setText(f"Planilha gravada: <a href=\"{QUrl.fromLocalFile(str(destino)).toString()}\">{destino.name}</a>")
        return destino


def abrir(projeto, edificio, executor: Callable, pai: QWidget | None = None, selecao=(), versao: Callable | None = None) -> JanelaListasDoAco:
    janela = JanelaListasDoAco(projeto, edificio, executor, pai, selecao)
    if versao is not None:
        janela.acompanhar(versao)
    janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    janela.show()
    return janela
