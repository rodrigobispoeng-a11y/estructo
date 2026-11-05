"""Desfazer/refazer por comando (B.4) com `QUndoStack`.

`AlterarValor` muda um valor por meio de funções de leitura e escrita. Alterações seguidas do
mesmo alvo dentro de um mesmo gesto (por exemplo, arrastar um ponto) se fundem num único passo
de desfazer: o desfazer volta ao valor de antes do gesto.
"""
from __future__ import annotations

from itertools import count
from typing import Any, Callable

from PySide6.QtGui import QUndoCommand

_ID_ALTERAR_VALOR = 1001
_gestos = count(1)


def novo_gesto() -> int:
    """Identificador de um gesto contínuo (chamar no início do arrastar)."""
    return next(_gestos)


class AlterarValor(QUndoCommand):
    def __init__(self, descricao: str, alvo: str, ler: Callable[[], Any], escrever: Callable[[Any], None],
                 novo: Any, gesto: int | None = None) -> None:
        super().__init__(descricao)
        self.alvo = alvo
        self.escrever = escrever
        self.antigo = ler()
        self.novo = novo
        self.gesto = gesto

    def id(self) -> int:  # noqa: A003 (nome do Qt)
        return _ID_ALTERAR_VALOR

    def redo(self) -> None:
        self.escrever(self.novo)

    def undo(self) -> None:
        self.escrever(self.antigo)

    def mergeWith(self, outro: QUndoCommand) -> bool:  # noqa: N802 (nome do Qt)
        if not isinstance(outro, AlterarValor):
            return False
        if self.gesto is None or outro.gesto != self.gesto or outro.alvo != self.alvo:
            return False
        self.novo = outro.novo
        return True
