"""Janela do manual (MA.1, 02/01/2027): os capítulos à esquerda, o texto com figuras à direita, a busca e o PDF. Abre
pelo menu «Manual do Estructo» da janela Sobre, pelo menu Arquivo e pelo botão «Ver no manual» da ajuda F1. Fica aberta
ao lado do programa (não trava a janela principal)."""
from __future__ import annotations

from collections.abc import Callable
from html import escape

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPixmap, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTextBrowser,
    QTextEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo_ui.manual.conteudo import Manual
from estructo_ui.manual.conversor import Estilo
from estructo_ui.manual.sumario import FIGURAS, PARTES, SUMARIO, capitulo, capitulo_do_comando
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

LARGURA_DO_TEXTO = 800
MARGEM = 18
INICIO = "inicio"
_LUGAR = Qt.ItemDataRole.UserRole


def estilo_da_tela() -> Estilo:
    c = CORES
    return Estilo(largura=LARGURA_DO_TEXTO, texto=c.texto, secundario=c.texto_secundario, destaque=c.petroleo_aba,
                  fio=c.borda, cabecalho=c.cabecalho_painel, quadro=c.hover_botao, corpo="10pt", pequeno="9pt",
                  h1="18pt", h2="13pt", h3="10.5pt")


class TextoDoManual(QTextBrowser):
    """O texto do capítulo, com as figuras reduzidas com suavização para a largura da coluna."""

    def loadResource(self, tipo, url):  # noqa: N802 (nome do Qt)
        nome = url.toString()
        if tipo == QTextDocument.ResourceType.ImageResource and nome.startswith("figura:"):
            arquivo, _, largura = nome.removeprefix("figura:").partition("?")
            imagem = QImage(str(FIGURAS / arquivo))
            limite = round(int(largura or LARGURA_DO_TEXTO) * self.devicePixelRatioF())
            if imagem.width() > limite:
                imagem = imagem.scaledToWidth(limite, Qt.TransformationMode.SmoothTransformation)
            return imagem
        return super().loadResource(tipo, url)


class JanelaFigura(QDialog):
    """A figura no tamanho original, com rolagem."""

    def __init__(self, arquivo: str, legenda: str, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaFiguraManual")
        self.setWindowTitle(legenda)
        imagem = QPixmap(str(FIGURAS / arquivo))
        rotulo = QLabel()
        rotulo.setPixmap(imagem)
        rolagem = QScrollArea()
        rolagem.setWidget(rotulo)
        rolagem.setAlignment(Qt.AlignmentFlag.AlignCenter)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.addWidget(rolagem)
        tela = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        self.resize(QSize(imagem.width() + 30, imagem.height() + 30).boundedTo(tela.size() * 0.95))


def montar_menu(menu: QMenu, abrir: Callable[[str], object], exportar: Callable[[], object]) -> QMenu:
    """O menu do manual (janela Sobre): o manual inteiro, cada parte com os capítulos e o PDF."""
    menu.addAction(icone("manual"), "Abrir o manual", lambda: abrir(INICIO)).setObjectName("manualInicio")
    menu.addSeparator()
    for parte, capitulos in PARTES:
        sub = menu.addMenu(parte)
        for c in capitulos:
            sub.addAction(c.nome + ("" if c.pronto else " (em redação)"),
                          lambda chave=c.chave: abrir(chave)).setObjectName(f"manual_{c.chave}")
    menu.addSeparator()
    menu.addAction("Exportar em PDF…", exportar).setObjectName("manualPdf")
    return menu


class JanelaManual(QDialog):
    def __init__(self, registro, pai: QWidget | None = None, *, extras: dict[str, str] | None = None) -> None:
        super().__init__(pai, Qt.WindowType.Window)
        self.setObjectName("janelaManual")
        self.setWindowTitle("Manual do Estructo")
        self.resize(1220, 800)
        self.manual = Manual(registro, extras)
        self.estilo = estilo_da_tela()
        self._lugar = ("", "")
        self._passado: list[tuple[str, str]] = []
        self._figuras: dict[str, str] = {}
        coluna = QVBoxLayout(self)
        topo = QHBoxLayout()
        self.busca = QLineEdit()
        self.busca.setObjectName("buscaManual")
        self.busca.setPlaceholderText("Buscar no manual: o que você quer fazer, um comando ou um assunto")
        self.busca.setClearButtonEnabled(True)
        self.busca.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        topo.addWidget(self.busca, 1)
        self.botao_voltar = self._botao("Voltar", "manualVoltar", self.voltar, topo)
        self.botao_anterior = self._botao("Capítulo anterior", "manualAnterior", lambda: self._vizinho(-1), topo)
        self.botao_proximo = self._botao("Próximo capítulo", "manualProximo", lambda: self._vizinho(1), topo)
        self.botao_pdf = self._botao("Exportar em PDF…", "manualExportar", self.exportar_pdf, topo)
        coluna.addLayout(topo)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreManual")
        self.arvore.setHeaderHidden(True)
        self.achados = QListWidget()
        self.achados.setObjectName("achadosManual")
        self.achados.setWordWrap(True)
        self.achados.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lado = QStackedWidget()
        self.lado.addWidget(self.arvore)
        self.lado.addWidget(self.achados)
        self.texto = TextoDoManual()
        self.texto.setObjectName("textoManual")
        self.texto.setOpenLinks(False)
        self.texto.setLineWrapMode(QTextEdit.LineWrapMode.FixedPixelWidth)
        self.texto.setLineWrapColumnOrWidth(LARGURA_DO_TEXTO + 2 * MARGEM)
        self.texto.document().setDocumentMargin(MARGEM)
        divisor.addWidget(self.lado)
        divisor.addWidget(self.texto)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([320, 880])
        coluna.addWidget(divisor, 1)
        self._espera = QTimer(self, singleShot=True, interval=150)
        self._espera.timeout.connect(self._buscar)
        self.busca.textChanged.connect(lambda _t: self._espera.start())
        self.busca.returnPressed.connect(self._abrir_primeiro_achado)
        self.achados.itemClicked.connect(self._abrir_achado)
        self.achados.itemActivated.connect(self._abrir_achado)
        self.arvore.itemClicked.connect(lambda item, _c: self._abrir_item(item))
        self.arvore.itemActivated.connect(lambda item, _c: self._abrir_item(item))
        self.texto.anchorClicked.connect(lambda url: self._seguir(url.toString()))
        self._montar_arvore()
        self.abrir(INICIO)

    def _botao(self, texto: str, nome: str, acao, onde) -> QPushButton:
        b = QPushButton(texto)
        b.setObjectName(nome)
        b.setAutoDefault(False)
        b.clicked.connect(lambda _m=False: acao())
        onde.addWidget(b)
        return b

    # ------------------------------------------------------------------ sumário
    def _montar_arvore(self) -> None:
        raiz = QTreeWidgetItem(["Início"])
        raiz.setData(0, _LUGAR, INICIO)
        self.arvore.addTopLevelItem(raiz)
        self._itens = {INICIO: raiz}
        for parte, capitulos in PARTES:
            no = QTreeWidgetItem([parte])
            fonte = no.font(0)
            fonte.setBold(True)
            no.setFont(0, fonte)
            self.arvore.addTopLevelItem(no)
            for c in capitulos:
                item = QTreeWidgetItem([c.nome])
                item.setData(0, _LUGAR, c.chave)
                item.setToolTip(0, c.resumo if c.pronto else f"{c.resumo} Em redação: por enquanto, a lista dos comandos.")
                if not c.pronto:
                    item.setForeground(0, QColor(CORES.texto_secundario))
                no.addChild(item)
                self._itens[c.chave] = item
            no.setExpanded(True)

    def _abrir_item(self, item: QTreeWidgetItem) -> None:
        lugar = item.data(0, _LUGAR)
        if lugar is None:
            item.setExpanded(not item.isExpanded())
            return
        chave, _, ancora = lugar.partition("/")
        self.abrir(chave, ancora)

    # ------------------------------------------------------------------ navegação
    @property
    def lugar(self) -> tuple[str, str]:
        return self._lugar

    def abrir(self, chave: str = INICIO, ancora: str = "", *, guardar: bool = True) -> None:
        """Mostra o capítulo (`inicio` é a folha de abertura) na seção `ancora`."""
        if guardar and self._lugar[0] and self._lugar != (chave, ancora):
            self._passado.append(self._lugar)
        if chave != self._lugar[0]:
            self._carregar(chave)
        self._lugar = (chave, ancora)
        self.texto.setExtraSelections([])
        if ancora and ancora != "topo":
            self.texto.scrollToAnchor(ancora)
        else:
            self.texto.verticalScrollBar().setValue(0)
        item = self._itens[chave]
        alvo = next((item.child(i) for i in range(item.childCount())
                     if item.child(i).data(0, _LUGAR) == f"{chave}/{ancora}"), item)
        self.arvore.setCurrentItem(alvo)
        self.botao_voltar.setEnabled(bool(self._passado))
        ordem = self._ordem()
        self.botao_anterior.setEnabled(ordem > 0)
        self.botao_proximo.setEnabled(ordem < len(SUMARIO))

    def _carregar(self, chave: str) -> None:
        antes = self._itens.get(self._lugar[0])
        if antes is not None and antes.childCount():
            antes.setExpanded(False)
        if chave == INICIO:
            self.texto.setHtml(self.manual.pagina_inicial(self.estilo))
            return
        pagina = self.manual.pagina(capitulo(chave), self.estilo)
        self._figuras = {arquivo: f"Figura {numero}. {legenda}" for numero, arquivo, legenda in pagina.figuras}
        self.texto.setHtml(pagina.html)
        item = self._itens[chave]
        if not item.childCount():
            for s in pagina.secoes[1:]:
                filho = QTreeWidgetItem([s.titulo])
                filho.setData(0, _LUGAR, f"{chave}/{s.ancora}")
                item.addChild(filho)
        item.setExpanded(True)

    def abrir_comando(self, id_: str) -> None:
        """A linha do comando na tabela do capítulo dele."""
        self.abrir(capitulo_do_comando(self.manual.registro.obter(id_)).chave, f"cmd.{id_}")

    def _ordem(self) -> int:
        """0 é a folha de abertura; depois, os capítulos na ordem do sumário."""
        return next((i for i, c in enumerate(SUMARIO, 1) if c.chave == self._lugar[0]), 0)

    def _vizinho(self, passo: int) -> None:
        n = self._ordem() + passo
        if 0 <= n <= len(SUMARIO):
            self.abrir(SUMARIO[n - 1].chave if n else INICIO)

    def voltar(self) -> None:
        if self._passado:
            self.abrir(*self._passado.pop(), guardar=False)

    def _seguir(self, endereco: str) -> None:
        if endereco.startswith("#cap/"):
            chave, _, ancora = endereco.removeprefix("#cap/").partition("/")
            self.abrir(chave, ancora)
        elif endereco.startswith("figura:"):
            arquivo = endereco.removeprefix("figura:")
            self.janela_figura = JanelaFigura(arquivo, self._figuras.get(arquivo, ""), self)
            self.janela_figura.open()
        elif endereco.startswith("estructo:cmd/"):
            self.ajuda_do_comando(endereco.removeprefix("estructo:cmd/"))

    def ajuda_do_comando(self, id_: str):
        from estructo_ui.ajuda_comandos import JanelaAjudaComandos
        self.janela_ajuda = JanelaAjudaComandos(self.manual.registro, self, extras=self.manual.extras, inicial=id_)
        self.janela_ajuda.ver_manual.connect(self.abrir_comando)
        self.janela_ajuda.open()
        return self.janela_ajuda

    # ------------------------------------------------------------------ busca
    def _buscar(self) -> None:
        self._espera.stop()
        texto = self.busca.text().strip()
        self.lado.setCurrentWidget(self.achados if texto else self.arvore)
        self.achados.clear()
        if not texto:
            self.texto.setExtraSelections([])
            return
        for a in self.manual.buscar(texto):
            item = QListWidgetItem()
            item.setData(_LUGAR, (a.capitulo, a.ancora))
            item.setToolTip(a.trecho)
            self.achados.addItem(item)
            rotulo = QLabel(f"<b>{escape(a.titulo)}</b><br><span style='color:{self.estilo.secundario}'>{escape(a.trecho)}</span>")
            rotulo.setWordWrap(True)
            rotulo.setContentsMargins(6, 5, 6, 5)
            rotulo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            largura = max(self.achados.viewport().width(), 200)
            item.setSizeHint(QSize(0, rotulo.heightForWidth(largura) + 2))
            self.achados.setItemWidget(item, rotulo)
        if not self.achados.count():
            item = QListWidgetItem(f"Nada no manual com «{texto}». Tente outra palavra, ou uma só.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.achados.addItem(item)

    def _abrir_achado(self, item: QListWidgetItem) -> None:
        lugar = item.data(_LUGAR)
        if lugar:
            self.abrir(*lugar)
            self._marcar_palavras(self.busca.text().split())

    def _abrir_primeiro_achado(self) -> None:
        self._buscar()
        if self.achados.count():
            self.achados.setCurrentRow(0)
            self._abrir_achado(self.achados.item(0))

    def _marcar_palavras(self, palavras: list[str]) -> None:
        marcas = []
        for p in palavras:
            cursor = self.texto.document().find(p) if len(p) > 1 else QTextCursor()
            while not cursor.isNull() and len(marcas) < 400:
                m = QTextEdit.ExtraSelection()
                m.cursor = cursor
                m.format.setBackground(QColor(CORES.selecao_lista))
                m.format.setForeground(QColor(CORES.selecao_lista_texto))
                marcas.append(m)
                cursor = self.texto.document().find(p, cursor)
        self.texto.setExtraSelections(marcas)

    # ------------------------------------------------------------------ PDF
    def exportar_pdf(self, caminho: str = "") -> str:
        """Grava o manual inteiro em PDF; devolve o caminho gravado, ou vazio."""
        from datetime import date

        from PySide6.QtGui import QCursor

        from estructo import versao
        from estructo_ui.manual import pdf
        if not caminho:
            caminho, _f = QFileDialog.getSaveFileName(self, "Exportar o manual em PDF", "Manual do Estructo.pdf", "PDF (*.pdf)")
        if not caminho:
            return ""
        QGuiApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            pdf.exportar(caminho, self.manual, versao.atual().numero, date.today().strftime("%d/%m/%Y"))
        except OSError as erro:
            QGuiApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Exportar em PDF", f"Não deu para gravar o arquivo.<br>{escape(str(erro))}")
            return ""
        QGuiApplication.restoreOverrideCursor()
        return caminho
