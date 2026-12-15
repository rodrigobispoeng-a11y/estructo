"""RR.11b (15/12/2026, OBRA-3): a calculadora isolada aparece antes de calcular o exemplo de partida.

Pedido do Eng. Rodrigo (15/12): tempos de abertura das calculadoras dentro da meta. Cada calculadora calculava o exemplo
no construtor, antes de a janela aparecer (laje 0,9–1,5 s, estaca 0,7–1,5, punção 0,6–0,8, bloco 0,5–0,8 até a 1ª
pintura). Aberta pelo menu (`adiado()`), ela aparece logo e calcula em seguida, com a janela de andamento de sempre; o
resultado é o mesmo. Fora dele (testes, código que lê o resultado logo depois de criar), calcula na hora, como antes."""
from __future__ import annotations

from contextlib import contextmanager

from PySide6.QtCore import QTimer

_ADIAR = [0]


@contextmanager
def adiado():
    """As calculadoras criadas aqui dentro calculam depois de aparecer."""
    _ADIAR[0] += 1
    try:
        yield
    finally:
        _ADIAR[0] -= 1


def calcular_ao_abrir(janela, calcular=None) -> None:
    """Chamada no fim do construtor no lugar de `janela.calcular()`."""
    calcular = calcular or janela.calcular
    if _ADIAR[0]:
        QTimer.singleShot(0, janela, lambda: calcular())
    else:
        calcular()
