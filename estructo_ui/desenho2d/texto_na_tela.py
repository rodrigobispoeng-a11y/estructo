"""Texto digitado na própria tela, como no AutoCAD (pedido do Eng. Rodrigo, 20/12/2026): «primeiro clicar na tela e
então digitar o texto; na tela aparece uma caixa com fundo transparente onde você digita, pode dar uma quebra de linha
e, ao finalizar, Enter ou clicar fora, o texto fica inserido na posição onde cliquei».

Comum ao modelador e aos editores de documento: `digitar(vista, ponto, altura_cena)` abre a caixa por cima da vista
(um `QGraphicsView`), com a letra do tamanho que o texto terá na tela, e espera o fim da digitação:

- Enter (ou Enter do teclado numérico) conclui; Shift+Enter (ou Ctrl+Enter) quebra a linha;
- clicar fora da caixa conclui (o clique não vai à vista: não vira o ponto de outro comando);
- Esc cancela (devolve None); texto vazio também devolve None.

A última linha fica com a linha de base no ponto clicado e a caixa cresce para cima a cada quebra, como o texto e a
nota do desenho (âncora de baixo à esquerda, `anotacoes.texto_simples`), então o que se digita já está onde vai ficar.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QEventLoop, QObject, QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QKeySequence
from PySide6.QtWidgets import QFrame, QPlainTextEdit

ALTURA_MINIMA_PX = 9.0          # letra mínima na caixa (zoom muito longe), para dar para ler o que se digita
ALTURA_MAXIMA_PX = 160.0
LARGURA_MINIMA_PX = 60.0
FOLGA_PX = 4.0                  # folga interna da caixa (borda tracejada afastada das letras)
COR_BORDA = "#1E88E5"           # a cor da seleção da tela (`desenho2d.selecao`): a caixa em edição se destaca


def tamanho_da_fonte(fonte: QFont, altura_maiuscula_px: float) -> float:
    """Tamanho em pixels que dá à fonte a altura de maiúscula pedida (o `TextoCad` mede o texto pela maiúscula)."""
    teste = QFont(fonte)
    teste.setPixelSize(100)
    cap = QFontMetricsF(teste).capHeight()
    return 100.0 * altura_maiuscula_px / cap if cap > 0 else altura_maiuscula_px / 0.7


class CaixaTextoNaTela(QPlainTextEdit):
    """A caixa transparente de digitação; `concluir()` e `cancelar()` encerram o laço de quem espera."""
    esc_proprio = True                                      # `teclas_globais`: o Esc cancela a digitação, não fecha a janela

    def __init__(self, vista, ponto_cena, altura_cena: float, atual: str = "", cor: str = "", familia: str = "") -> None:
        super().__init__(vista.viewport())
        self.vista, self.ponto = vista, QPointF(float(ponto_cena[0]), float(ponto_cena[1]))
        self.resultado: str | None = None
        self.terminou = False
        self._laco: QEventLoop | None = None
        self.setObjectName("tc_texto_na_tela")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTabChangesFocus(True)
        self.document().setDocumentMargin(FOLGA_PX)
        from estructo_ui.desenho2d.anotacoes import fonte_na_tela
        fonte = QFont(familia or fonte_na_tela("Romans")[0])
        escala = abs(vista.transform().m11()) or 1.0
        cap_px = min(max(altura_cena * escala, ALTURA_MINIMA_PX), ALTURA_MAXIMA_PX)
        px = max(1, round(tamanho_da_fonte(fonte, cap_px)))
        fonte.setPixelSize(px)
        self.setFont(fonte)
        # a letra na cor do marcador da vista (a que se vê sobre o fundo claro ou escuro da planta e do documento)
        if cor:
            cor = QColor(cor)
        elif hasattr(vista, "cor_do_marcador"):
            cor = QColor(vista.cor_do_marcador())
        elif isinstance(getattr(vista, "cores", None), dict) and "marcador" in vista.cores:
            cor = QColor(vista.cores["marcador"])
        else:
            cor = vista.palette().text().color()
        # fundo transparente (o desenho aparece por baixo) e contorno tracejado na cor da seleção
        # (a fonte vai também na folha de estilo: a do tema põe tamanho em toda caixa e passaria por cima do setFont)
        self.setStyleSheet(f"QPlainTextEdit#tc_texto_na_tela {{ background: transparent; color: {cor.name()}; "
                           f"border: 1px dashed {COR_BORDA}; padding: 0px; font-family: '{fonte.family()}'; "
                           f"font-size: {px}px; }}")
        self.ensurePolished()
        self.viewport().setAutoFillBackground(False)
        self.setToolTip("Enter conclui; Shift+Enter quebra a linha; Esc cancela; clicar fora também conclui (" +
                        QKeySequence(QKeySequence.StandardKey.Undo).toString() + " desfaz a digitação)")
        self.textChanged.connect(self.ajustar)
        if atual:
            self.setPlainText(atual)
            self.selectAll()
        self.ajustar()

    # --- posição e tamanho ---------------------------------------------------------------------------------------
    def ajustar(self) -> None:
        """A caixa cobre o texto digitado, com a linha de base da última linha no ponto clicado."""
        fm = QFontMetricsF(self.font())
        linhas = self.toPlainText().split("\n") or [""]
        largura = max(fm.horizontalAdvance(t or " ") for t in linhas) + fm.horizontalAdvance("M")
        n = len(linhas)
        altura = n * fm.lineSpacing() + 2 * FOLGA_PX + 2
        largura = max(largura + 2 * FOLGA_PX + 4, LARGURA_MINIMA_PX)
        p = self.vista.mapFromScene(self.ponto)
        base_ultima = FOLGA_PX + 1 + (n - 1) * fm.lineSpacing() + fm.ascent()
        self.setGeometry(round(p.x() - FOLGA_PX - 1), round(p.y() - base_ultima), round(largura), round(altura))

    # --- teclas e fim ----------------------------------------------------------------------------------------------
    def event(self, evento):
        # digitando, toda tecla sem Ctrl/Alt é da caixa: letras soltas não disparam atalhos de uma tecla do modelador,
        # o Esc não encerra o comando pela janela e o Enter não conclui outro comando
        livres = Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.KeypadModifier
        if evento.type() == QEvent.Type.ShortcutOverride and not (evento.modifiers() & ~livres):
            evento.accept()
            return True
        return super().event(evento)

    def keyPressEvent(self, evento):
        tecla, mods = evento.key(), evento.modifiers()
        if tecla == Qt.Key.Key_Escape:
            self.cancelar()
            return
        if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if mods & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier):
                self.textCursor().insertText("\n")
                return
            self.concluir()
            return
        super().keyPressEvent(evento)

    def focusOutEvent(self, evento):
        super().focusOutEvent(evento)
        if evento.reason() in (Qt.FocusReason.MouseFocusReason, Qt.FocusReason.TabFocusReason,
                               Qt.FocusReason.ActiveWindowFocusReason):
            self.concluir()

    def concluir(self) -> None:
        if self.terminou:
            return
        texto = self.toPlainText().rstrip()
        self._encerrar(texto if texto.strip() else None)

    def cancelar(self) -> None:
        if not self.terminou:
            self._encerrar(None)

    def _encerrar(self, resultado: str | None) -> None:
        self.terminou, self.resultado = True, resultado
        self.hide()
        if self._laco is not None and self._laco.isRunning():
            self._laco.quit()

    def esperar(self) -> str | None:
        """Mostra a caixa, dá o foco e espera o Enter, o clique fora ou o Esc (laço local, como o `exec` das janelas)."""
        self.show()
        self.raise_()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        if not self.terminou:
            self._laco = QEventLoop()
            self._laco.exec()
        self._laco = None
        return self.resultado


class _CliqueFora(QObject):
    """Filtro na área da vista: clicar fora da caixa conclui a digitação e o clique (apertar e soltar) não chega à
    vista, para não virar o ponto de outro comando."""

    def __init__(self, caixa: CaixaTextoNaTela) -> None:
        self.area = caixa.vista.viewport()
        super().__init__(self.area)
        self.caixa: CaixaTextoNaTela | None = caixa
        self.engolir_soltar = False

    def soltar(self) -> None:
        """Sai da vista; com o soltar do clique que concluiu ainda por vir, só depois dele."""
        self.caixa = None
        if not self.engolir_soltar:
            self.area.removeEventFilter(self)
            self.deleteLater()

    def eventFilter(self, obj, evento):
        if obj is not self.area:
            return False
        tipo = evento.type()
        if tipo == QEvent.Type.MouseButtonRelease and self.engolir_soltar:
            self.engolir_soltar = False
            if self.caixa is None:
                self.soltar()
            return True
        c = self.caixa
        if c is None or c.terminou:
            return False
        if tipo in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            if not c.geometry().contains(evento.position().toPoint()):
                self.engolir_soltar = True
                c.concluir()
                return True
        return False


def caixa(vista, ponto_cena, altura_cena: float, atual: str = "", cor: str = "") -> CaixaTextoNaTela:
    """A caixa pronta (sem mostrar), com o filtro do clique fora: os testes digitam nela sem o laço."""
    c = CaixaTextoNaTela(vista, ponto_cena, altura_cena, atual, cor)
    filtro = _CliqueFora(c)
    vista.viewport().installEventFilter(filtro)
    c._filtro = filtro
    return c


def digitar(vista, ponto_cena, altura_cena: float, atual: str = "", cor: str = "") -> str | None:
    """Abre a caixa no ponto (coordenadas da cena) com a letra da altura dada (maiúscula, unidades da cena) e devolve o
    texto digitado (com as quebras de linha), ou None no Esc ou com o texto vazio."""
    c = caixa(vista, ponto_cena, altura_cena, atual, cor)
    try:
        return c.esperar()
    finally:
        c._filtro.soltar()
        c.deleteLater()
        vista.setFocus(Qt.FocusReason.OtherFocusReason)
