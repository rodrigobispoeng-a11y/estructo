"""Botões com opções extras que se abrem ao passar o mouse (J.25, pedido do Eng. Rodrigo, 11/11/2026 22h37).

Um botão com lista (a seta ao lado de Cota linear no ribbon, os grupos da barra flutuante do 3D, Corte e Exibir da
planta) abre a lista depois de o mouse parar `ATRASO_ABRIR_MS` sobre ele, embaixo do botão, e fecha sozinho quando o
mouse fica `ATRASO_FECHAR_MS` fora do botão e da lista. Passar por cima sem parar não abre nada (o mouse que cruza o
ribbon não pisca menus). O clique continua como antes."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QTimer
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QToolButton

ATIVO = True
ATRASO_ABRIR_MS = 350
ATRASO_FECHAR_MS = 450
PASSO_MS = 80


def _cursor_real() -> QPoint:
    return QCursor.pos()


posicao_do_cursor = _cursor_real          # os testes trocam por um cursor de mentira


class _Expansor(QObject):
    def __init__(self, botao: QToolButton) -> None:
        super().__init__(botao)
        self.botao = botao
        self.abrir = QTimer(self)
        self.abrir.setSingleShot(True)
        self.abrir.timeout.connect(self._abrir)
        self.vigia = QTimer(self)
        self.vigia.setInterval(PASSO_MS)
        self.vigia.timeout.connect(self._vigiar)
        self.fora_ms = 0
        self.aberto_por_mim = False
        botao.installEventFilter(self)

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nome do Qt)
        tipo = evento.type()
        if tipo == QEvent.Type.Enter and ATIVO and self.botao.isEnabled():
            self.abrir.start(ATRASO_ABRIR_MS)
        elif tipo in (QEvent.Type.Leave, QEvent.Type.MouseButtonPress):
            self.abrir.stop()                  # passou direto, ou clicou (o clique abre/age como sempre)
        return False

    def _abrir(self) -> None:
        menu = self.botao.menu()
        if menu is None or menu.isVisible() or not self.botao.isVisible():
            return
        if not self.botao.rect().contains(self.botao.mapFromGlobal(posicao_do_cursor())):
            return
        self.fora_ms = 0
        self.aberto_por_mim = True
        menu.aboutToHide.connect(self._fechou)
        self.vigia.start()
        menu.popup(self.botao.mapToGlobal(self.botao.rect().bottomLeft()))

    def _fechou(self) -> None:
        self.vigia.stop()
        self.aberto_por_mim = False
        try:
            self.botao.menu().aboutToHide.disconnect(self._fechou)
        except (RuntimeError, TypeError):
            pass

    def _vigiar(self) -> None:
        menu = self.botao.menu()
        if menu is None or not menu.isVisible():
            self._fechou()
            return
        p = posicao_do_cursor()
        dentro = (self.botao.rect().contains(self.botao.mapFromGlobal(p)) or menu.geometry().contains(p)
                  or _num_submenu(menu, p))
        self.fora_ms = 0 if dentro else self.fora_ms + PASSO_MS
        if self.fora_ms >= ATRASO_FECHAR_MS:
            menu.close()


def _num_submenu(menu, p: QPoint) -> bool:
    for acao in menu.actions():
        sub = acao.menu()
        if sub is not None and sub.isVisible() and (sub.geometry().contains(p) or _num_submenu(sub, p)):
            return True
    return False


def ligar(botao: QToolButton) -> QToolButton:
    """Liga a abertura ao passar o mouse no botão (uma vez só)."""
    if not ligado(botao):
        botao._expansor = _Expansor(botao)
    return botao


def ligado(botao: QToolButton) -> bool:
    return getattr(botao, "_expansor", None) is not None
