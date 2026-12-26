"""Peças pequenas de tela usadas pela janela principal e pelas janelas de entrada."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu

from estructo_ui.tema.qt import icone


def faixa_aviso(texto: str, tipo: str = "ambar", nome_icone: str = "aviso") -> QFrame:
    quadro = QFrame()
    quadro.setProperty("aviso", tipo)
    linha = QHBoxLayout(quadro)
    linha.setContentsMargins(8, 4, 8, 4)
    simbolo = QLabel()
    simbolo.setPixmap(icone(nome_icone).pixmap(16, 16))
    linha.addWidget(simbolo)
    linha.addWidget(QLabel(texto), 1)
    return quadro


class MenuQueFicaAberto(QMenu):
    """Menu em que marcar e desmarcar não fecha (pedido de 20/12/2026, filtro de seleção): as ações marcáveis e as
    com a propriedade `fica_aberto` agem e o menu continua na tela; as demais («Só vigas»...) fecham como sempre.
    Fecha com Esc ou com um clique fora."""

    def _fica(self, acao) -> bool:
        return acao is not None and acao.isEnabled() and (acao.isCheckable() or bool(acao.property("fica_aberto")))

    def mouseReleaseEvent(self, evento) -> None:
        acao = self.actionAt(evento.position().toPoint())
        if self._fica(acao):
            acao.trigger()
            return
        super().mouseReleaseEvent(evento)

    def keyPressEvent(self, evento) -> None:
        acao = self.activeAction()
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self._fica(acao):
            acao.trigger()
            return
        super().keyPressEvent(evento)
