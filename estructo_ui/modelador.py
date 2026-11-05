"""Modelador (C.14): área de desenho da planta com ribbon própria de inserção e a vista 3D em
divisão com a planta ou destacada numa janela própria (PLANEJAMENTO 3.4 e 5).

Só layout e comportamento das janelas. Não há desenho: a planta e o 3D continuam "em construção"
até os ADRs do motor vetorial 2D e do renderer 3D (gate G02). Os comandos de lançamento vêm do
registro de comandos (ids das abas de elemento); sem ação registrada, o registro informa
"em construção". Nada aqui altera o projeto: pavimento ativo, seleção e modo do 3D são estado da
tela, não dados do modelo.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, QRect, QSize, Qt, Signal
from PySide6.QtGui import QActionGroup, QGuiApplication
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QMainWindow, QMenu, QSizePolicy, QSplitter, QTabWidget, QToolBar,
    QToolButton, QVBoxLayout, QWidget,
)

from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.preferencias import GeometriaJanela, Preferencias
from estructo_ui.ribbon import COMANDO_ABRIR_MODELADOR, GRANDE, GrupoRibbon, ItemRibbon, _Grupo, separador_vertical
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

AMBIENTE_MODELADOR = "Modelador"

# --- comandos (todos passam pelo registro; ids novos só os que não existiam) ----------------
COMANDO_SAIR_MODELADOR = "modelador.sair"
COMANDO_SELECIONAR = "modelador.selecionar"
COMANDO_MEDIR = "modelador.medir"
COMANDO_3D = "modelador.3d"                       # alterna: só planta ↔ último modo com 3D
COMANDO_3D_SO_PLANTA = "modelador.3d_so_planta"
COMANDO_3D_LADO_A_LADO = "modelador.3d_lado_a_lado"
COMANDO_3D_EMPILHADO = "modelador.3d_empilhado"
COMANDO_3D_DESTACAR = "modelador.3d_destacar"
COMANDO_3D_DEVOLVER = "modelador.3d_devolver"

# Modos da vista 3D (C.14.2)
SO_PLANTA, LADO_A_LADO, EMPILHADO, DESTACADO = "so_planta", "lado_a_lado", "empilhado", "destacado"
MODOS_3D: dict[str, str] = {
    SO_PLANTA: "Só planta",
    LADO_A_LADO: "Planta + 3D lado a lado",
    EMPILHADO: "Planta + 3D empilhados",
    DESTACADO: "3D em janela própria",
}
# Texto curto no botão "3D" (o estado aparece em texto, não só pelo realce do botão)
ROTULO_CURTO_3D: dict[str, str] = {
    SO_PLANTA: "3D: oculto", LADO_A_LADO: "3D: lado a lado", EMPILHADO: "3D: empilhado", DESTACADO: "3D: janela",
}
COMANDO_DO_MODO: dict[str, str] = {
    SO_PLANTA: COMANDO_3D_SO_PLANTA, LADO_A_LADO: COMANDO_3D_LADO_A_LADO,
    EMPILHADO: COMANDO_3D_EMPILHADO, DESTACADO: COMANDO_3D_DESTACAR,
}


def _g(id_, rotulo, ic):
    return ItemRibbon(id_, rotulo, ic, GRANDE)


def _p(id_, rotulo, ic):
    return ItemRibbon(id_, rotulo, ic)


# Ribbon do Modelador. Lançamento: os MESMOS ids das abas de elemento (Vigas, Pilares, Lajes,
# Fundações, Reservatórios, Muros de arrimo) e da aba Modelagem (Abertura, Eixos, Capturas); o
# rótulo do botão é curto, o do registro continua o da aba de origem.
GRUPOS_MODELADOR: tuple[GrupoRibbon, ...] = (
    GrupoRibbon("Modelador", (_g(COMANDO_SAIR_MODELADOR, "Sair do Modelador", "fechar"),)),
    GrupoRibbon("Elementos", (
        _g("vigas.lancar", "Viga", "viga"), _g("pilares.lancar", "Pilar", "pilar"),
        _g("lajes.lancar", "Laje", "laje"), _g("fundacoes.lancar", "Fundação", "fundacoes"),
        _g("reservatorios.lancar", "Reservatório", "abertura"), _g("muros.lancar", "Muro de arrimo", "camadas"),
    )),
    GrupoRibbon("Apoio", (_p("modelagem.eixos", "Eixos", "eixos"), _p("modelagem.abertura", "Abertura", "abertura"))),
    GrupoRibbon("Ferramentas", (_p(COMANDO_SELECIONAR, "Selecionar", "selecionar"),
                                _p(COMANDO_MEDIR, "Medir distância", "medir"),
                                _p("modelagem.capturas", "Capturas", "capturas"))),
)
# Grupo "Vista": o botão 3D (com menu dos modos) e o menu de painéis
ITEM_PAINEIS = _p("janela.paineis", "Painéis", "camadas")

# Comandos do Modelador que não estão em botão próprio da ribbon (menu do 3D, janela destacada)
COMANDOS_VISTA_3D: tuple[ItemRibbon, ...] = (
    _g(COMANDO_3D, "3D (mostrar/ocultar)", "vista3d"),
    _p(COMANDO_3D_SO_PLANTA, MODOS_3D[SO_PLANTA], "planta"),
    _p(COMANDO_3D_LADO_A_LADO, MODOS_3D[LADO_A_LADO], "vista3d"),
    _p(COMANDO_3D_EMPILHADO, MODOS_3D[EMPILHADO], "vista3d"),
    _p(COMANDO_3D_DESTACAR, MODOS_3D[DESTACADO], "janela"),
    _p(COMANDO_3D_DEVOLVER, "Devolver o 3D à janela principal", "enquadrar"),
)


def itens_do_modelador() -> list[tuple[str, ItemRibbon]]:
    """(grupo, item) de todos os comandos do Modelador, para o registro cadastrar os ids novos."""
    itens = [(g.nome, i) for g in GRUPOS_MODELADOR for i in g.itens]
    itens.append(("Vista", ITEM_PAINEIS))
    itens.extend(("Vista", i) for i in COMANDOS_VISTA_3D)
    return itens


assert COMANDO_ABRIR_MODELADOR not in {i.id for _, i in itens_do_modelador()}


# --- estado compartilhado das vistas --------------------------------------------------------
@dataclass(frozen=True)
class PavimentoAtivo:
    """Ocorrência de pavimento ativa nas vistas (estado da tela; `InstanciaPavimento` do domínio)."""
    edificio_id: str
    pavimento_id: str
    indice: int          # 1..repeticoes
    nome: str            # nome da ocorrência (ex.: "Tipo 3")


class ContextoVistas(QObject):
    """Pavimento ativo e seleção, os mesmos para planta, 3D (acoplado ou destacado) e árvore.
    Só estado da interface: nada daqui é gravado no projeto nem entra no desfazer."""

    alterado = Signal()

    def __init__(self, pai: QObject | None = None) -> None:
        super().__init__(pai)
        self.pavimento: PavimentoAtivo | None = None
        self.selecao: tuple[tuple[object, str], ...] = ()   # (chave, rótulo) de cada item

    def definir_pavimento(self, pavimento: PavimentoAtivo | None) -> None:
        if pavimento != self.pavimento:
            self.pavimento = pavimento
            self.alterado.emit()

    def definir_selecao(self, itens) -> None:
        itens = tuple(itens)
        if itens != self.selecao:
            self.selecao = itens
            self.alterado.emit()

    def texto_selecao(self) -> str:
        n = len(self.selecao)
        if n == 0:
            return "nenhuma"
        if n == 1:
            return f"1 item ({self.selecao[0][1]})"
        return f"{n} itens"

    def texto(self) -> str:
        pav = self.pavimento.nome if self.pavimento else "nenhum"
        return f"Pavimento: {pav} · Seleção: {self.texto_selecao()}"


def rotulo_ocorrencia(instancia, perfil: str) -> str:
    """Rótulo de uma ocorrência no seletor: nome e cota N.O na unidade de apresentação."""
    try:
        unidade = unidade_de_apresentacao("comprimento", perfil)
    except KeyError:
        unidade = "m"
    try:
        cota = formatar_numero(de_interna(float(instancia.cota), "comprimento", unidade), 2)
    except (TypeError, ValueError):
        cota = "?"
    return f"{instancia.nome} · N.O {cota} {unidade}"


# --- vistas ----------------------------------------------------------------------------------
class Vista(QWidget):
    """Vista vazia com a barra de ferramentas do Conceito A, o contexto (pavimento e seleção) e o
    aviso de construção. O desenho entra com os ADRs do G02."""

    def __init__(self, tipo: str, contexto: ContextoVistas | None = None) -> None:
        super().__init__()
        self.tipo = tipo
        self.setObjectName(f"vista_{tipo}")
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        barra = QToolBar()
        barra.setIconSize(QSize(18, 18))
        nomes = ["selecionar", "mao", "zoom_mais", "zoom_menos", "enquadrar", "janela", "camadas"]
        if tipo == "3d":
            nomes = ["selecionar", "vista3d", "mao", "zoom_mais", "enquadrar", "camadas"]
        for nome in nomes:
            acao = barra.addAction(icone(nome), nome)
            acao.setEnabled(nome == "selecionar")
        espaco = QWidget()
        espaco.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        barra.addWidget(espaco)
        self.rotulo_contexto = QLabel("")
        self.rotulo_contexto.setObjectName(f"contexto_{tipo}")
        self.rotulo_contexto.setProperty("class", "contextoVista")
        barra.addWidget(self.rotulo_contexto)
        coluna.addWidget(barra)
        corpo = QWidget()
        corpo.setStyleSheet(f"background:{CORES.fundo_vista};")
        caixa = QVBoxLayout(corpo)
        caixa.addStretch(1)
        if tipo == "3d":
            texto = "Vista 3D em construção — aguarda ADR do renderer 3D (G02)"
        else:
            texto = "Planta em construção — aguarda ADR do motor vetorial 2D (G02)"
        aviso = faixa_aviso(texto)
        aviso.setObjectName(f"avisoConstrucao_{tipo}")
        caixa.addWidget(aviso, 0, Qt.AlignmentFlag.AlignCenter)
        caixa.addStretch(1)
        coluna.addWidget(corpo, 1)
        self.contexto = contexto
        if contexto is not None:
            contexto.alterado.connect(self.atualizar)
            self.atualizar()

    def titulo(self) -> str:
        base = "3D" if self.tipo == "3d" else "Planta"
        pav = self.contexto.pavimento if self.contexto else None
        return f"{base} • {pav.nome}" if pav else base

    def atualizar(self) -> None:
        if self.contexto is not None:
            self.rotulo_contexto.setText(self.contexto.texto())


# --- ribbon do Modelador ----------------------------------------------------------------------
class RibbonModelador(QWidget):
    """Ribbon compacta do Modelador: sair, pavimento, elementos, ferramentas e vista."""

    comandoAcionado = Signal(str)
    pavimentoEscolhido = Signal(object)   # PavimentoAtivo
    edificioEscolhido = Signal(str)       # id do edifício

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("ribbonModelador")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        linha = QHBoxLayout(self)
        linha.setContentsMargins(4, 2, 4, 2)
        linha.setSpacing(4)
        self.botoes: dict[str, QToolButton] = {}

        def grupo(g: GrupoRibbon) -> None:
            widget = _Grupo(g, self.comandoAcionado.emit, icone_grande=24, largura_minima=48)
            self.botoes.update(widget.botoes)
            linha.addWidget(widget)
            linha.addWidget(separador_vertical())

        grupo(GRUPOS_MODELADOR[0])
        linha.addWidget(self._grupo_pavimento())
        linha.addWidget(separador_vertical())
        for g in GRUPOS_MODELADOR[1:]:
            grupo(g)
        linha.addWidget(self._grupo_vista())
        linha.addStretch(1)
        self._ocorrencias: list[PavimentoAtivo] = []

    def _coluna_com_rotulo(self, nome: str, conteudo) -> QWidget:
        caixa = QWidget()
        caixa.setObjectName(f"grupoRibbon_{nome}")
        coluna = QVBoxLayout(caixa)
        coluna.setContentsMargins(4, 2, 4, 2)
        coluna.setSpacing(2)
        coluna.addLayout(conteudo, 1)
        rotulo = QLabel(nome)
        rotulo.setProperty("class", "rotuloGrupoRibbon")
        rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        coluna.addWidget(rotulo)
        return caixa

    def _grupo_pavimento(self) -> QWidget:
        grade = QVBoxLayout()
        grade.setSpacing(2)
        marca = QLabel(AMBIENTE_MODELADOR)
        marca.setObjectName("marcaModelador")
        self.linha_edificio = QWidget()
        le = QHBoxLayout(self.linha_edificio)
        le.setContentsMargins(0, 0, 0, 0)
        le.addWidget(QLabel("Edifício"))
        self.seletor_edificio = QComboBox()
        self.seletor_edificio.setObjectName("seletorEdificio")
        self.seletor_edificio.setMinimumWidth(170)
        le.addWidget(self.seletor_edificio, 1)
        lp = QHBoxLayout()
        lp.setContentsMargins(0, 0, 0, 0)
        simbolo = QLabel()
        simbolo.setPixmap(icone("pavimento").pixmap(16, 16))
        lp.addWidget(simbolo)
        lp.addWidget(QLabel("Pavimento"))
        self.seletor_pavimento = QComboBox()
        self.seletor_pavimento.setObjectName("seletorPavimento")
        self.seletor_pavimento.setMinimumWidth(190)
        self.seletor_pavimento.setToolTip("Pavimento ativo da planta e do 3D (ocorrências do edifício, do topo para a base)")
        lp.addWidget(self.seletor_pavimento, 1)
        grade.addWidget(self.linha_edificio)
        grade.addLayout(lp)
        grade.addStretch(1)
        self.seletor_pavimento.currentIndexChanged.connect(self._ao_escolher_pavimento)
        self.seletor_edificio.currentIndexChanged.connect(self._ao_escolher_edificio)
        return self._coluna_com_rotulo("Pavimento", grade)

    def _grupo_vista(self) -> QWidget:
        linha = QHBoxLayout()
        linha.setSpacing(2)
        botao = QToolButton()
        botao.setObjectName(COMANDO_3D)
        botao.setIcon(icone("vista3d"))
        botao.setIconSize(QSize(24, 24))
        botao.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        botao.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        botao.setCheckable(True)
        botao.setAutoRaise(True)
        botao.setMinimumWidth(112)   # cabe "3D: lado a lado" com a seta do menu
        botao.clicked.connect(lambda _=False: self.comandoAcionado.emit(COMANDO_3D))
        self.menu_3d = QMenu(botao)
        self.menu_3d.setObjectName("menu3d")
        grupo = QActionGroup(self.menu_3d)
        grupo.setExclusive(True)
        self.acoes_modo: dict[str, object] = {}
        for modo, rotulo in MODOS_3D.items():
            acao = self.menu_3d.addAction(icone("janela" if modo == DESTACADO else
                                                "planta" if modo == SO_PLANTA else "vista3d"), rotulo)
            acao.setCheckable(True)
            acao.setObjectName(f"modo3d_{modo}")
            grupo.addAction(acao)
            acao.triggered.connect(lambda _=False, m=modo: self.comandoAcionado.emit(COMANDO_DO_MODO[m]))
            self.acoes_modo[modo] = acao
        botao.setMenu(self.menu_3d)
        self.botao_3d = botao
        self.botoes[COMANDO_3D] = botao
        linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignTop)
        paineis = QToolButton()
        paineis.setObjectName(ITEM_PAINEIS.id)
        paineis.setText(ITEM_PAINEIS.rotulo)
        paineis.setIcon(icone(ITEM_PAINEIS.icone))
        paineis.setIconSize(QSize(16, 16))
        paineis.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        paineis.setAutoRaise(True)
        paineis.clicked.connect(lambda _=False: self.comandoAcionado.emit(ITEM_PAINEIS.id))
        self.botoes[ITEM_PAINEIS.id] = paineis
        linha.addWidget(paineis, 0, Qt.AlignmentFlag.AlignTop)
        return self._coluna_com_rotulo("Vista", linha)

    # --- estado mostrado --------------------------------------------------------------------
    def mostrar_modo_3d(self, modo: str) -> None:
        self.botao_3d.setText(ROTULO_CURTO_3D[modo])
        self.botao_3d.setChecked(modo != SO_PLANTA)
        self.botao_3d.setToolTip(f"3D: {MODOS_3D[modo]}. Clique para mostrar/ocultar; seta para escolher o modo.")
        self.acoes_modo[modo].setChecked(True)

    def definir_edificios(self, edificios: list[tuple[str, str]], ativo: str | None) -> None:
        """(id, nome) dos edifícios do projeto; a linha só aparece com mais de um."""
        self.seletor_edificio.blockSignals(True)
        self.seletor_edificio.clear()
        for id_, nome in edificios:
            self.seletor_edificio.addItem(icone("edificio"), nome, id_)
        indice = next((i for i, (id_, _) in enumerate(edificios) if id_ == ativo), 0)
        if edificios:
            self.seletor_edificio.setCurrentIndex(indice)
        self.seletor_edificio.blockSignals(False)
        self.linha_edificio.setVisible(len(edificios) > 1)

    def definir_ocorrencias(self, ocorrencias: list[tuple[PavimentoAtivo, str]], ativa: PavimentoAtivo | None,
                            vazio: str) -> None:
        """Ocorrências do edifício ativo (já na ordem de exibição) e a ativa."""
        self.seletor_pavimento.blockSignals(True)
        self.seletor_pavimento.clear()
        self._ocorrencias = [o for o, _ in ocorrencias]
        for ocorrencia, rotulo in ocorrencias:
            self.seletor_pavimento.addItem(rotulo)
        if not ocorrencias:
            self.seletor_pavimento.addItem(vazio)
        self.seletor_pavimento.setEnabled(bool(ocorrencias))
        if ativa in self._ocorrencias:
            self.seletor_pavimento.setCurrentIndex(self._ocorrencias.index(ativa))
        self.seletor_pavimento.blockSignals(False)

    def ocorrencias(self) -> list[PavimentoAtivo]:
        return list(self._ocorrencias)

    def _ao_escolher_pavimento(self, indice: int) -> None:
        if 0 <= indice < len(self._ocorrencias):
            self.pavimentoEscolhido.emit(self._ocorrencias[indice])

    def _ao_escolher_edificio(self, indice: int) -> None:
        id_ = self.seletor_edificio.itemData(indice)
        if id_:
            self.edificioEscolhido.emit(id_)


# --- janela própria do 3D ---------------------------------------------------------------------
class JanelaVista3D(QMainWindow):
    """Janela de nível superior com a vista 3D destacada (pode ir para outro monitor). Fechar a
    janela devolve o 3D à janela principal (pedido `fechada`); nada se perde."""

    fechada = Signal()
    comandoAcionado = Signal(str)

    def __init__(self, contexto: ContextoVistas, pai: QWidget | None = None) -> None:
        super().__init__(pai, Qt.WindowType.Window)
        self.setObjectName("janelaVista3D")
        self.contexto = contexto
        barra = QToolBar("3D")
        barra.setObjectName("barraJanela3D")
        barra.setMovable(False)
        barra.setIconSize(QSize(18, 18))
        barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.acao_devolver = barra.addAction(icone("enquadrar"), "Devolver à janela principal")
        self.acao_devolver.setObjectName("devolver3d")
        self.acao_devolver.triggered.connect(lambda _=False: self.comandoAcionado.emit(COMANDO_3D_DEVOLVER))
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, barra)
        contexto.alterado.connect(self.atualizar)
        self.atualizar()

    def atualizar(self) -> None:
        pav = self.contexto.pavimento
        # o pavimento e a seleção aparecem também na barra da própria vista (Vista.rotulo_contexto)
        self.setWindowTitle(f"ESTRUCTO | 3D • {pav.nome}" if pav else "ESTRUCTO | 3D")

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.fechada.emit()
        super().closeEvent(evento)


def posicionar_janela(geometria: GeometriaJanela | None, telas: dict[str, QRect], principal: str,
                      tela_padrao: str | None = None) -> tuple[QRect, str]:
    """Retângulo e monitor para abrir a janela 3D destacada.

    - Monitor gravado existe: mesma posição, encolhida e deslocada para caber nele.
    - Monitor gravado não existe mais (ou geometria estragada/ausente): tela principal (ou
      `tela_padrao`, a da janela principal, quando não há nada gravado), centrada, com o tamanho
      gravado limitado à tela ou, sem gravação, 60 % × 70 % da tela."""
    if geometria is not None and geometria.tela in telas:
        nome = geometria.tela
    elif geometria is not None:
        nome = principal
    else:
        nome = tela_padrao if tela_padrao in telas else principal
    area = telas[nome]
    if geometria is None:
        largura, altura = int(area.width() * 0.6), int(area.height() * 0.7)
    else:
        largura, altura = min(geometria.largura, area.width()), min(geometria.altura, area.height())
    if geometria is not None and geometria.tela == nome:
        x = min(max(geometria.x, area.left()), area.left() + area.width() - largura)
        y = min(max(geometria.y, area.top()), area.top() + area.height() - altura)
    else:
        x = area.left() + (area.width() - largura) // 2
        y = area.top() + (area.height() - altura) // 2
    return QRect(x, y, largura, altura), nome


def telas_disponiveis() -> tuple[dict[str, QRect], str]:
    """Área útil de cada monitor, por nome, e o nome do principal."""
    telas = {s.name(): s.availableGeometry() for s in QGuiApplication.screens()}
    principal = QGuiApplication.primaryScreen()
    return telas, principal.name() if principal else next(iter(telas), "")


# --- área de desenho (widget central) ---------------------------------------------------------
class AreaDesenho(QWidget):
    """Widget central: ribbon do Modelador (só no ambiente Modelador) e as vistas Planta e 3D.

    O 3D tem quatro modos (MODOS_3D). Destacado, a MESMA vista 3D muda de pai para a janela
    própria; ao voltar, retorna à divisão: o estado (contexto, futura câmera) não se perde."""

    modo3dAlterado = Signal(str)

    def __init__(self, contexto: ContextoVistas, preferencias: Preferencias) -> None:
        super().__init__()
        self.setObjectName("areaDesenho")
        self.contexto = contexto
        self.preferencias = preferencias
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        self.ribbon_modelador = RibbonModelador()
        self.ribbon_modelador.hide()
        coluna.addWidget(self.ribbon_modelador)
        self.vista_planta = Vista("planta", contexto)
        self.vista_3d = Vista("3d", contexto)
        self.abas_planta = self._abas(self.vista_planta)
        self.abas_3d = self._abas(self.vista_3d)
        self.divisor = QSplitter(Qt.Orientation.Horizontal)
        self.divisor.setObjectName("divisorVistas")
        self.divisor.addWidget(self.abas_planta)
        self.divisor.addWidget(self.abas_3d)
        self.divisor.setChildrenCollapsible(False)
        coluna.addWidget(self.divisor, 1)
        self.janela_3d: JanelaVista3D | None = None
        self.modo_3d = LADO_A_LADO
        self.ultimo_modo_com_3d = LADO_A_LADO      # volta do "só planta"
        self.ultima_divisao = LADO_A_LADO          # volta da janela destacada (fechar ou devolver)
        self._tamanhos: dict[str, list[int]] = {}
        contexto.alterado.connect(self._atualizar_titulos)
        self.ribbon_modelador.mostrar_modo_3d(self.modo_3d)
        self._atualizar_titulos()

    @staticmethod
    def _abas(vista: Vista) -> QTabWidget:
        abas = QTabWidget()
        abas.setObjectName("vistas")
        abas.setTabsClosable(False)  # fechar/abrir vistas entra com as vistas reais (G02)
        abas.setMovable(True)
        abas.addTab(vista, vista.titulo())
        return abas

    def _atualizar_titulos(self) -> None:
        self.abas_planta.setTabText(0, self.vista_planta.titulo())
        if self.abas_3d.count():
            self.abas_3d.setTabText(0, self.vista_3d.titulo())

    # --- modos do 3D --------------------------------------------------------------------
    def criar_janela_3d(self) -> JanelaVista3D:
        if self.janela_3d is None:
            self.janela_3d = JanelaVista3D(self.contexto, self.window())
            self.janela_3d.fechada.connect(self._ao_fechar_janela_3d)
            self.janela_3d.resize(800, 600)
        return self.janela_3d

    def alternar_3d(self) -> None:
        self.definir_modo_3d(self.ultimo_modo_com_3d if self.modo_3d == SO_PLANTA else SO_PLANTA)

    def devolver_3d(self) -> None:
        """Traz o 3D destacado de volta para a divisão (o último modo dividido usado)."""
        self.definir_modo_3d(self.ultima_divisao)

    def definir_modo_3d(self, modo: str) -> None:
        if modo not in MODOS_3D:
            raise ValueError(f"modo do 3D desconhecido: {modo}")
        if modo == self.modo_3d:
            if modo == DESTACADO and self.janela_3d is not None:
                self.janela_3d.show()
                self.janela_3d.raise_()
                self.janela_3d.activateWindow()
            return
        if self.modo_3d in (LADO_A_LADO, EMPILHADO):
            self._tamanhos[self.modo_3d] = self.divisor.sizes()
        if self.modo_3d == DESTACADO:
            self._recolher_janela_3d()
        if modo in (LADO_A_LADO, EMPILHADO):
            self.divisor.setOrientation(Qt.Orientation.Horizontal if modo == LADO_A_LADO else Qt.Orientation.Vertical)
            self.abas_3d.show()
            total = sum(self.divisor.sizes()) or 2
            self.divisor.setSizes(self._tamanhos.get(modo) or [total // 2, total - total // 2])
        elif modo == SO_PLANTA:
            self.abas_3d.hide()
        else:
            self._destacar_3d()
        self.modo_3d = modo
        if modo != SO_PLANTA:
            self.ultimo_modo_com_3d = modo
        if modo in (LADO_A_LADO, EMPILHADO):
            self.ultima_divisao = modo
        self.ribbon_modelador.mostrar_modo_3d(modo)
        self.modo3dAlterado.emit(modo)

    def _destacar_3d(self) -> None:
        janela = self.criar_janela_3d()
        self.abas_3d.removeTab(0)
        self.abas_3d.hide()
        janela.setCentralWidget(self.vista_3d)
        self.vista_3d.show()
        telas, principal = telas_disponiveis()
        minha_tela = self.window().screen().name() if self.window().screen() else None
        geometria = self.preferencias.ler_geometria_janela_3d()
        retangulo, _ = posicionar_janela(geometria, telas, principal, minha_tela)
        janela.setGeometry(retangulo)
        if geometria is not None and geometria.maximizada and geometria.tela in telas:
            janela.showMaximized()
        else:
            janela.show()
        janela.raise_()

    def _recolher_janela_3d(self) -> None:
        """Grava a geometria da janela, devolve a vista 3D às abas e esconde a janela."""
        janela = self.janela_3d
        if janela is None:
            return
        self.guardar_geometria_3d()
        vista = janela.takeCentralWidget()
        if vista is not None:
            self.abas_3d.insertTab(0, vista, self.vista_3d.titulo())
        janela.hide()

    def guardar_geometria_3d(self) -> None:
        janela = self.janela_3d
        if janela is None or not janela.isVisible():
            return
        maximizada = janela.isMaximized()
        r = janela.normalGeometry() if maximizada and janela.normalGeometry().isValid() else janela.geometry()
        tela = janela.screen().name() if janela.screen() else ""
        self.preferencias.gravar_geometria_janela_3d(
            GeometriaJanela(r.x(), r.y(), r.width(), r.height(), tela, maximizada))

    def _ao_fechar_janela_3d(self) -> None:
        if self.modo_3d == DESTACADO:
            self.devolver_3d()

    def encerrar(self) -> None:
        """Fechamento do programa: grava a posição da janela 3D e a esconde."""
        if self.modo_3d == DESTACADO and self.janela_3d is not None:
            self.guardar_geometria_3d()
            self.janela_3d.hide()


__all__ = [
    "AMBIENTE_MODELADOR", "AreaDesenho", "ContextoVistas", "GRUPOS_MODELADOR", "JanelaVista3D", "MODOS_3D",
    "PavimentoAtivo", "RibbonModelador", "Vista", "itens_do_modelador", "posicionar_janela", "rotulo_ocorrencia",
]
