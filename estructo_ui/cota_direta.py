"""IU.TM3 (25/12/2026): a cota da peça escolhida, que se clica e digita, como na modificação direta do Tekla.

Um quadro pequeno sobre o desenho com o comprimento. O clique abre o campo; Enter aplica, Esc desiste, e o botão das setas troca a ponta que anda.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit, QToolButton

from estructo import unidades as un
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar


class CotaDireta(QFrame):
    aplicada = Signal(str, float, bool)          # id, comprimento (m), se anda a ponta inicial
    pontaMudou = Signal()                        # o campo abriu, fechou ou trocou a ponta: o desenho marca a que anda

    def __init__(self, pai, grandeza: str, casas: int) -> None:
        super().__init__(pai)
        self.setObjectName("cotaDireta")
        pintar(self, lambda: f"QFrame#cotaDireta {{ background: {CORES.fundo_painel}; border: 1px solid {CORES.petroleo}; border-radius: 3px; }}"
                             "QFrame#cotaDireta QToolButton { border: none; padding: 1px 4px; }")
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.grandeza, self.casas = grandeza, casas
        self.ident, self.comprimento, self.do_inicio = "", 0.0, False
        linha = QHBoxLayout(self)
        linha.setContentsMargins(2, 1, 2, 1)
        linha.setSpacing(2)
        self.botao = QToolButton(toolTip="Comprimento da peça: clique para digitar outro")
        self.botao.clicked.connect(self.editar)
        self.campo = QLineEdit()
        self.campo.setFixedWidth(76)
        self.campo.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.campo.setToolTip("Enter aplica, Esc desiste")
        self.campo.installEventFilter(self)
        self.unidade = QLabel()
        self.trocar = QToolButton(icon=icone("inverter"), toolTip="Troca a ponta que anda, marcada no desenho")
        self.trocar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.trocar.clicked.connect(self.trocar_ponta)
        for w in (self.botao, self.campo, self.unidade, self.trocar):
            linha.addWidget(w)
        self._abrir(False)
        self.hide()

    # --- o que mostra -------------------------------------------------------------------------------------------------
    def mostrar(self, ident: str, comprimento: float) -> None:
        if ident != self.ident or abs(comprimento - self.comprimento) > 1e-9:
            self._abrir(False)
        if ident != self.ident:
            self.do_inicio = False
        self.ident, self.comprimento = ident, comprimento
        self.escrever(comprimento)
        self.show()

    def esconder(self) -> None:
        if self.ident:
            self._abrir(False)
        self.ident = ""
        self.hide()

    def escrever(self, comprimento: float) -> None:
        """O texto da cota; com a ponta na mão, o comprimento que a peça vai ter."""
        self.botao.setText(f"{self._numero(comprimento)} {un.unidade_de_apresentacao(self.grandeza)}")
        self.adjustSize()

    def por_no_meio(self, x: float, y: float) -> None:
        """Centrada em (x, y) do desenho, sem sair dele."""
        area = self.parentWidget()
        alvo = QPoint(round(max(0, min(x - self.width() / 2, area.width() - self.width()))),
                      round(max(0, min(y - self.height() / 2, area.height() - self.height()))))
        if alvo != self.pos():
            self.move(alvo)

    @property
    def editando(self) -> bool:
        return not self.campo.isHidden()

    @property
    def ponta(self) -> int | None:
        """A ponta que anda (0 ou 1) com o campo aberto; None com ele fechado."""
        return None if not self.editando else 0 if self.do_inicio else 1

    # --- digitar ------------------------------------------------------------------------------------------------------
    def _numero(self, v: float) -> str:
        return un.formatar_numero(un.em_apresentacao(v, self.grandeza), self.casas)

    def _abrir(self, aberto: bool) -> None:
        mudou = self.editando != aberto
        self.botao.setVisible(not aberto)
        for w in (self.campo, self.unidade, self.trocar):
            w.setVisible(aberto)
        self.adjustSize()
        if mudou:
            self.pontaMudou.emit()

    def editar(self) -> None:
        self.unidade.setText(un.unidade_de_apresentacao(self.grandeza))
        self.campo.setText(self._numero(self.comprimento).replace(".", ""))
        self._abrir(True)
        self.campo.setFocus()
        self.campo.selectAll()

    def trocar_ponta(self) -> None:
        self.do_inicio = not self.do_inicio
        self.pontaMudou.emit()

    def aplicar(self) -> None:
        try:
            valor = un.para_interna(float(self.campo.text().strip().replace(",", ".")), self.grandeza, un.unidade_de_apresentacao(self.grandeza))
        except ValueError:
            self.campo.selectAll()
            return
        self._abrir(False)
        self._devolver_foco()
        if abs(valor - self.comprimento) > 1e-9:
            self.aplicada.emit(self.ident, valor, self.do_inicio)

    def _devolver_foco(self) -> None:
        if (area := self.parentWidget()) is not None:
            area.setFocus()

    def eventFilter(self, quem, ev) -> bool:  # noqa: N802
        if quem is self.campo:
            tecla = ev.key() if ev.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress) else None
            if tecla in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
                ev.accept()                                        # antes dos atalhos da janela
                if ev.type() == QEvent.Type.KeyPress:
                    if tecla == Qt.Key.Key_Escape:
                        self._abrir(False)
                        self._devolver_foco()
                    else:
                        self.aplicar()
                return True
            if ev.type() == QEvent.Type.FocusOut and ev.reason() == Qt.FocusReason.MouseFocusReason:
                self._abrir(False)
        return super().eventFilter(quem, ev)

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        ev.accept()                                                # o clique na moldura não vai ao desenho
