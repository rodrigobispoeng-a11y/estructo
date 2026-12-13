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
    return True


def desinstalar() -> None:
    global _ligado
    if _ligado is not None:
        try:
            _ligado.awake.disconnect(prioridade.tela_acordou)
            _ligado.aboutToBlock.disconnect(prioridade.tela_parada)
        except (RuntimeError, TypeError):
            pass
    _ligado = None
    prioridade.desinstalar()
