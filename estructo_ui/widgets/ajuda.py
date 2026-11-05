"""Botão de ajuda (ⓘ) com janela explicativa (D.4.1, pedido do Eng. Rodrigo em 05/11/2026).

A tela mostra rótulos curtos e faixas de uma linha; a explicação longa (detalhe, norma, motivo,
hipótese adotada) fica num `BotaoAjuda` ao lado do campo, rótulo ou cabeçalho de grupo. Regras de
redação em `docs/interface/guia-de-textos.md`.

Comportamento da janela explicativa (popup próprio, não o tooltip nativo):
- passar o mouse sobre o ⓘ abre a janela depois de `ATRASO_ABRIR_MS`;
- sair do ⓘ fecha depois de `ATRASO_FECHAR_MS`, a menos que o mouse tenha entrado na janela (que
  continua aberta para ler ou selecionar e copiar o texto) ou voltado ao botão;
- clique, Enter ou Espaço (com o ⓘ em foco pelo Tab) abrem a janela "fixada": fica aberta até novo
  clique/Enter/Espaço, Esc, clique fora ou Tab para outro campo;
- Esc fecha a janela aberta sem fechar o diálogo que contém o botão;
- a janela fica sempre inteira dentro da área útil da tela (abre abaixo do ⓘ; sem espaço, acima; perto
  da borda direita da janela, alinhada pela direita do ⓘ);
- largura máxima `LARGURA_MAXIMA_PX`, texto com quebra de linha e selecionável;
- `accessibleName` = "Ajuda: <título>" e `accessibleDescription` = texto, para leitor de tela.

Cores e espaços só dos tokens do tema (`estructo_ui.tema`, regras `#botaoAjuda`, `#janelaAjuda`).
Sem lógica de domínio: o texto vem pronto de quem usa o componente.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QFrame, QGroupBox, QHBoxLayout, QLabel, QStyle, QStyleOptionGroupBox, QToolButton, QVBoxLayout,
    QWidget,
)

from estructo_ui.tema import ESPACOS
from estructo_ui.tema.qt import icone

ATRASO_ABRIR_MS = 300
ATRASO_FECHAR_MS = 250
LARGURA_MAXIMA_PX = 420
TAMANHO_BOTAO_PX = ESPACOS.icone_pequeno_px + ESPACOS.unidade_px   # 20 px: alvo de clique folgado
_MARGEM = 3 * ESPACOS.unidade_px                                    # 12 px dentro da janela
_DISTANCIA = ESPACOS.unidade_px                                     # 4 px entre o ⓘ e a janela


class JanelaAjuda(QFrame):
    """Janela explicativa: título em negrito e texto com quebra, selecionável. Janela de topo sem
    moldura e sem roubar o foco (tipo dica), filha do botão (some com ele)."""

    mouseEntrou = Signal()
    mouseSaiu = Signal()

    def __init__(self, pai: QWidget) -> None:
        super().__init__(pai, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("janelaAjuda")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(_MARGEM, _MARGEM - ESPACOS.unidade_px, _MARGEM, _MARGEM)
        caixa.setSpacing(ESPACOS.unidade_px)
        self.rotulo_titulo = QLabel()
        self.rotulo_titulo.setObjectName("tituloAjuda")
        self.rotulo_titulo.setTextFormat(Qt.TextFormat.PlainText)
        self.rotulo_titulo.setWordWrap(True)
        self.rotulo_texto = QLabel()
        self.rotulo_texto.setObjectName("textoAjuda")
        self.rotulo_texto.setTextFormat(Qt.TextFormat.PlainText)
        self.rotulo_texto.setWordWrap(True)
        self.rotulo_texto.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                                  | Qt.TextInteractionFlag.TextSelectableByKeyboard)
        caixa.addWidget(self.rotulo_titulo)
        caixa.addWidget(self.rotulo_texto)
        self.mouse_dentro = False

    def definir(self, titulo: str, texto: str) -> None:
        """Troca o conteúdo e recalcula o tamanho: a largura natural do texto, até o máximo."""
        self.rotulo_titulo.setText(titulo)
        self.rotulo_texto.setText(texto)
        self.setAccessibleName(titulo)
        self.setAccessibleDescription(texto)
        self.ensurePolished()
        natural = max([self.rotulo_texto.fontMetrics().horizontalAdvance(linha) for linha in texto.split("\n")]
                      + [self.rotulo_titulo.fontMetrics().horizontalAdvance(titulo)]) + 2
        largura = min(natural + 2 * _MARGEM, LARGURA_MAXIMA_PX)
        altura = self.layout().totalHeightForWidth(largura)
        self.setFixedSize(largura, max(altura, self.layout().totalMinimumSize().height()))

    # --- eventos -----------------------------------------------------------------------------
    def enterEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.mouse_dentro = True
        self.mouseEntrou.emit()
        super().enterEvent(evento)

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.mouse_dentro = False
        self.mouseSaiu.emit()
        super().leaveEvent(evento)


class BotaoAjuda(QToolButton):
    """ⓘ discreto que abre a `JanelaAjuda` com `titulo` e `texto` (ver o docstring do módulo).
    `definir_texto` troca o conteúdo depois (texto que depende do estado da tela)."""

    ajudaAberta = Signal()
    ajudaFechada = Signal()

    def __init__(self, titulo: str, texto: str, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("botaoAjuda")
        self.setIcon(icone("ajuda"))
        self.setIconSize(QSize(ESPACOS.icone_pequeno_px - 2, ESPACOS.icone_pequeno_px - 2))
        self.setFixedSize(TAMANHO_BOTAO_PX, TAMANHO_BOTAO_PX)
        self.setAutoRaise(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._titulo, self._texto = "", ""
        self.janela: JanelaAjuda | None = None   # criada na primeira abertura
        self.fixada = False
        self.mouse_no_botao = False
        self._filtro_instalado = False
        self.temporizador_abrir = QTimer(self)
        self.temporizador_abrir.setSingleShot(True)
        self.temporizador_abrir.setInterval(ATRASO_ABRIR_MS)
        self.temporizador_abrir.timeout.connect(lambda: self.abrir(fixada=False))
        self.temporizador_fechar = QTimer(self)
        self.temporizador_fechar.setSingleShot(True)
        self.temporizador_fechar.setInterval(ATRASO_FECHAR_MS)
        self.temporizador_fechar.timeout.connect(self._ao_expirar_fechar)
        self.clicked.connect(self._alternar)
        self.definir_texto(titulo, texto)

    # --- API -----------------------------------------------------------------------------------
    def titulo(self) -> str:
        return self._titulo

    def texto(self) -> str:
        return self._texto

    def definir_texto(self, titulo: str, texto: str) -> None:
        self._titulo, self._texto = titulo, texto
        self.setAccessibleName(f"Ajuda: {titulo}")
        self.setAccessibleDescription(texto)
        if self.aberta():
            self.janela.definir(titulo, texto)
            self._posicionar()

    def aberta(self) -> bool:
        return self.janela is not None and self.janela.isVisible()

    def abrir(self, fixada: bool = False) -> None:
        self.temporizador_abrir.stop()
        self.temporizador_fechar.stop()
        self.fixada = self.fixada or fixada
        if self.janela is None:
            self.janela = JanelaAjuda(self)
            self.janela.mouseEntrou.connect(self.temporizador_fechar.stop)
            self.janela.mouseSaiu.connect(self._ao_sair)
        if self.aberta():
            return
        self.janela.definir(self._titulo, self._texto)
        self._posicionar()
        self.janela.show()
        self.janela.raise_()
        if not self._filtro_instalado:
            QApplication.instance().installEventFilter(self)
            self._filtro_instalado = True
        self.ajudaAberta.emit()

    def fechar(self) -> None:
        self.temporizador_abrir.stop()
        self.temporizador_fechar.stop()
        self.fixada = False
        if self._filtro_instalado:
            QApplication.instance().removeEventFilter(self)
            self._filtro_instalado = False
        if self.aberta():
            self.janela.hide()
            self.janela.mouse_dentro = False
            self.ajudaFechada.emit()

    # --- posição ---------------------------------------------------------------------------------
    def _posicionar(self) -> None:
        """Abaixo do ⓘ, alinhada à esquerda dele (à direita, se passaria da janela); sem espaço
        embaixo, acima; sempre dentro da área útil da tela que contém o botão."""
        janela = self.janela
        abaixo = self.mapToGlobal(QPoint(0, self.height() + _DISTANCIA))
        tela = self.screen().availableGeometry() if self.screen() is not None else QRect(abaixo, janela.size())
        largura, altura = min(janela.width(), tela.width()), min(janela.height(), tela.height())
        x = abaixo.x()
        if x + largura > self.window().frameGeometry().right() + 1:   # passaria da janela: alinha à direita do ⓘ
            x = self.mapToGlobal(QPoint(self.width(), 0)).x() - largura
        x = min(max(x, tela.left()), tela.right() - largura + 1)
        y = abaixo.y()
        if y + altura > tela.bottom() + 1:
            y = self.mapToGlobal(QPoint(0, 0)).y() - _DISTANCIA - altura
        y = min(max(y, tela.top()), tela.bottom() - altura + 1)
        janela.move(x, y)

    # --- mouse e teclado -------------------------------------------------------------------------
    def _alternar(self) -> None:
        """Clique, Enter ou Espaço: abre fixada; se já estava fixada, fecha. Aberta só pelo mouse
        (sem fixar), o clique fixa em vez de fechar (quem clica quer ler)."""
        if self.aberta() and self.fixada:
            self.fechar()
        else:
            self.abrir(fixada=True)

    def _ao_sair(self) -> None:
        if not self.fixada:
            self.temporizador_fechar.start()

    def _ao_expirar_fechar(self) -> None:
        dentro = self.mouse_no_botao or (self.janela is not None and self.janela.mouse_dentro)
        if not dentro and not self.fixada:
            self.fechar()

    def enterEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.mouse_no_botao = True
        self.temporizador_fechar.stop()
        if not self.aberta():
            self.temporizador_abrir.start()
        super().enterEvent(evento)

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.mouse_no_botao = False
        self.temporizador_abrir.stop()
        if self.aberta():
            self._ao_sair()
        super().leaveEvent(evento)

    def keyPressEvent(self, evento) -> None:  # noqa: N802
        tecla = evento.key()
        if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not evento.isAutoRepeat():
            self._alternar()
            evento.accept()
            return
        if tecla == Qt.Key.Key_Escape and self.aberta():
            self.fechar()
            evento.accept()
            return
        super().keyPressEvent(evento)

    def focusOutEvent(self, evento) -> None:  # noqa: N802
        if self.aberta() and evento.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self.fechar()
        super().focusOutEvent(evento)

    def hideEvent(self, evento) -> None:  # noqa: N802
        self.fechar()
        super().hideEvent(evento)

    def eventFilter(self, obj: QObject, evento: QEvent) -> bool:  # noqa: N802
        """Enquanto a janela está aberta: Esc fecha (e não chega ao diálogo); clique fora do ⓘ e da
        janela fecha a janela fixada."""
        if not self.aberta():
            return False
        tipo = evento.type()
        if tipo == QEvent.Type.KeyPress and evento.key() == Qt.Key.Key_Escape:
            self.fechar()
            return True
        if tipo == QEvent.Type.MouseButtonPress and self.fixada and isinstance(obj, QWidget):
            ponto = evento.globalPosition().toPoint()
            no_botao = QRect(self.mapToGlobal(QPoint(0, 0)), self.size()).contains(ponto)
            if not no_botao and not self.janela.frameGeometry().contains(ponto):
                self.fechar()
        return False


class _AjudaNoTitulo(QObject):
    """Mantém o ⓘ logo depois do título de um QGroupBox (o título não é um widget)."""

    def __init__(self, grupo: QGroupBox, botao: BotaoAjuda) -> None:
        super().__init__(grupo)
        self.grupo, self.botao = grupo, botao
        # o tema reserva, à direita do título, o espaço do ⓘ (a linha da moldura não passa por ele)
        grupo.setProperty("comAjuda", True)
        grupo.style().unpolish(grupo)
        grupo.style().polish(grupo)
        grupo.installEventFilter(self)
        self.posicionar()

    def posicionar(self) -> None:
        grupo = self.grupo
        opcao = QStyleOptionGroupBox()
        grupo.initStyleOption(opcao)
        rotulo = grupo.style().subControlRect(QStyle.ComplexControl.CC_GroupBox, opcao,
                                              QStyle.SubControl.SC_GroupBoxLabel, grupo)
        if rotulo.isEmpty():   # estilo sem o retângulo do rótulo: mede o texto
            rotulo = QRect(3 * ESPACOS.unidade_px, 0, grupo.fontMetrics().horizontalAdvance(grupo.title()),
                           grupo.fontMetrics().height())
        # o retângulo é só o do texto; o ⓘ entra na folga à direita reservada pelo tema (padding do título)
        x = rotulo.right() + 1 + ESPACOS.unidade_px // 2
        y = max(rotulo.center().y() - self.botao.height() // 2 + 1, 0)
        self.botao.move(x, y)
        self.botao.raise_()

    def eventFilter(self, obj: QObject, evento: QEvent) -> bool:  # noqa: N802
        if evento.type() in (QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.StyleChange,
                             QEvent.Type.FontChange, QEvent.Type.Polish):
            self.posicionar()
        return False


def com_ajuda(alvo: QWidget | str, titulo: str, texto: str) -> QWidget:
    """Põe um ⓘ ao lado de `alvo` e devolve o que deve entrar no layout:
    - texto (str), QLabel ou botão/caixa de marcar: contêiner [rótulo ⓘ] (serve de rótulo de linha do
      QFormLayout);
    - QGroupBox: o próprio grupo, com o ⓘ logo depois do título;
    - outro widget (campo): contêiner [campo ⓘ], o campo com a folga.
    O botão fica em `.botao_ajuda` do objeto devolvido."""
    if isinstance(alvo, QGroupBox):
        botao = BotaoAjuda(titulo, texto, alvo)
        alvo.botao_ajuda = botao
        alvo._ajuda_no_titulo = _AjudaNoTitulo(alvo, botao)
        return alvo
    if isinstance(alvo, str):
        alvo = QLabel(alvo)
    conteiner = QWidget()
    conteiner.setObjectName("comAjuda")
    linha = QHBoxLayout(conteiner)
    linha.setContentsMargins(0, 0, 0, 0)
    linha.setSpacing(ESPACOS.unidade_px)
    botao = BotaoAjuda(titulo, texto)
    if isinstance(alvo, (QLabel, QAbstractButton)):   # rótulo, caixa de marcar: ⓘ logo depois do texto
        linha.addWidget(alvo)
        linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignVCenter)
        linha.addStretch(1)
    else:
        linha.addWidget(alvo, 1)
        linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignVCenter)
    conteiner.alvo = alvo
    conteiner.botao_ajuda = botao
    return conteiner
