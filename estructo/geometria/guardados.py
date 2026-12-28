"""O que já foi calculado para a mesma entrada (MT.1): a vista de trabalho, o 3D e as perspectivas refazem a estrutura metálica a cada comando, e de
um comando para o outro muda uma peça em milhares. Sem Qt.

A chave é o valor da entrada (`repr`, que separa até 0,0 de −0,0), nunca o edifício nem o id do objeto: desfazer e refazer devolvem objetos iguais, e a
peça que mudou tem outra chave. Quem usa objetos na chave pelo `id()` passa-os em `vivos`, que os segura enquanto a entrada existir. O resultado é de
todos: quem recebe não o altera.
"""
from __future__ import annotations

import threading
from collections import OrderedDict


class Chave(tuple):
    """Uma tupla comprida (a seção de um painel) que entra em muitas chaves: o `hash` dela sai uma vez."""
    def __hash__(self) -> int:
        try:
            return self._hash
        except AttributeError:
            self._hash = tuple.__hash__(self)
            return self._hash


class Guardados:
    def __init__(self, maximo: int) -> None:
        self.maximo, self._memo, self._trava = maximo, OrderedDict(), threading.Lock()

    def __call__(self, chave, fazer, vivos=()):
        with self._trava:
            pronto = self._memo.get(chave)
            if pronto is not None:
                self._memo.move_to_end(chave)
                return pronto[0]
        valor = fazer()                                  # fora da trava: a vista e o 3D leem em linhas diferentes
        with self._trava:
            self._memo[chave] = valor, vivos
            if len(self._memo) > self.maximo:
                self._memo.popitem(last=False)
        return valor

    def __contains__(self, chave) -> bool:
        return chave in self._memo

    def limpar(self) -> None:
        with self._trava:
            self._memo.clear()
