"""M11 (13/12/2026): liga o despachante de eventos do Qt à prioridade cooperativa (`estructo.prioridade`).

`awake` (o laço de eventos acordou: vai tratar eventos) marca a tela ocupada; `aboutToBlock` (o laço vai dormir à
espera de eventos) marca a tela parada. As linhas de fundo marcadas (3D, malhas, miniaturas) esperam enquanto a tela
está ocupada há mais de `prioridade.LIMIAR_S`. Chamado no `app.py`, uma vez, depois do `QApplication`.
"""
from __future__ import annotations

from PySide6.QtCore import QAbstractEventDispatcher

from estructo import prioridade

_ligado = None


def instalar() -> bool:
    """Liga os avisos do despachante da linha da tela. Idempotente; False se não há despachante (sem laço do Qt)."""
    global _ligado
    if _ligado is not None:
        return True
    despachante = QAbstractEventDispatcher.instance()
    if despachante is None:
        return False
    despachante.awake.connect(prioridade.tela_acordou)
    despachante.aboutToBlock.connect(prioridade.tela_parada)
    _ligado = despachante
    prioridade.instalar()
    _ligar_batida()
    _ligar_entradas()
    return True


_vigia_entradas = None


def _ligar_entradas() -> None:
    """IU.F117 (15/12/2026): o mouse, o teclado e a roda avisam `prioridade.entrada_do_usuario` (filtro de eventos da
    aplicação; só lê o tipo do evento e o deixa seguir)."""
    global _vigia_entradas
    from PySide6.QtCore import QCoreApplication, QEvent, QObject
    app = QCoreApplication.instance()
    if app is None:
        return
    tipos = frozenset((QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick,
                       QEvent.Type.MouseMove, QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.Wheel))
    aviso = prioridade.entrada_do_usuario

    class _VigiaEntradas(QObject):
        def eventFilter(self, _objeto, evento) -> bool:  # noqa: N802 (nome do Qt)
            if evento.type() in tipos:
                aviso()
            return False

    _vigia_entradas = _VigiaEntradas(app)
    app.installEventFilter(_vigia_entradas)


_batida = None


def _ligar_batida() -> None:
    """IU.F89 (14/12/2026): a batida da tela (`prioridade.bater`), um temporizador preciso do laço de eventos."""
    global _batida
    from PySide6.QtCore import QCoreApplication, Qt, QTimer
    app = QCoreApplication.instance()
    if app is None:
        return
    _batida = QTimer(app)
    _batida.setTimerType(Qt.TimerType.PreciseTimer)
    _batida.setInterval(round(prioridade.BATIDA_S * 1000))
    _batida.timeout.connect(prioridade.bater)
    prioridade.bater()
    _batida.start()


def desinstalar() -> None:
    global _ligado, _batida
    if _ligado is not None:
        try:
            _ligado.awake.disconnect(prioridade.tela_acordou)
            _ligado.aboutToBlock.disconnect(prioridade.tela_parada)
        except (RuntimeError, TypeError):
            pass
    _ligado = None
    if _batida is not None:
        try:
            _batida.stop()
            _batida.deleteLater()
        except RuntimeError:
            pass
        _batida = None
    global _vigia_entradas
    if _vigia_entradas is not None:
        try:
            app = _vigia_entradas.parent()
            if app is not None:
                app.removeEventFilter(_vigia_entradas)
            _vigia_entradas.deleteLater()
        except RuntimeError:
            pass
        _vigia_entradas = None
    prioridade.desinstalar()
