"""Observadores do VTK que não prendem a janela fechada (27/12/2026).

O VTK guarda, no C++, uma referência forte à função dada ao `AddObserver`. Se ela alcança a vista (`self` num `lambda` ou o
método preso ao objeto) e a vista guarda a janela do VTK, forma-se um ciclo que passa pelo C++: o coletor do Python não o
vê, e a vista fechada fica na memória, com a malha e as figuras, até o programa sair.
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QObject


def fraco(metodo, com_args: bool = True):
    """O método, para o `AddObserver`, sem segurar o objeto dele; depois que o objeto se vai, não faz nada. Sem `com_args`, é
    chamado sem o objeto do VTK e o nome do evento."""
    ref = weakref.WeakMethod(metodo)

    def chamar(*args):
        f = ref()
        return None if f is None else f(*args if com_args else ())
    return chamar


def soltar_na_destruicao(interator, *outros) -> None:
    """O `QVTKRenderWindowInteractor` observa o próprio interator do VTK com métodos dele, o mesmo ciclo: quando o Qt destrói o
    widget, saem os observadores do interator, da janela e dos `outros` objetos do VTK. Um interator do próprio VTK, sem widget, não tem esse ciclo."""
    if not isinstance(interator, QObject):
        return
    objetos = (interator._Iren, interator.GetRenderWindow(), *outros)  # noqa: SLF001 (o do VTK, sem o widget)
    interator.destroyed.connect(lambda *_: [o.RemoveAllObservers() for o in objetos])
