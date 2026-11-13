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


class InserirNaLista(QUndoCommand):
    """Põe um objeto numa lista do modelo (ex.: um pilar no edifício); desfazer o tira."""

    def __init__(self, descricao: str, lista: list, objeto: Any) -> None:
        super().__init__(descricao)
        self.lista, self.objeto = lista, objeto

    def redo(self) -> None:
        self.lista.append(self.objeto)

    def undo(self) -> None:
        self.lista.remove(self.objeto)


class TrocarEstado(QUndoCommand):
    """Desfazer por instantâneo: guarda o estado inteiro antes e depois (ex.: as seções de um
    pilar por planta, que uma regra de escopo ou de nasce/morre não sabe refazer ao contrário)."""

    def __init__(self, descricao: str, restaurar: Callable[[Any], None], antes: Any, depois: Any) -> None:
        super().__init__(descricao)
        self.restaurar, self.antes, self.depois = restaurar, antes, depois

    def redo(self) -> None:
        self.restaurar(self.depois)

    def undo(self) -> None:
        self.restaurar(self.antes)


class ComandoDominio(QUndoCommand):
    """Borda do H.2: um comando de domínio (`estructo.modelo.comandos`) no `QUndoStack`.

    O domínio executa no construtor (validação e rollback acontecem antes do push; se recusar,
    `ComandoRecusado` sobe e nada entra na pilha). O primeiro `redo` do push não refaz nada;
    os seguintes e os `undo` andam junto com as pilhas do `Historico`."""

    def __init__(self, historico, diferenca, ao_aplicar=None, chave=None, origem: str = "usuario") -> None:
        super().__init__(diferenca.descricao)
        self.historico = historico
        self.chave = chave                  # J.22: o pavimento em que a ação foi feita (a pilha dele)
        self.origem = origem                # M.2b (ADR-0008, 6): "usuario" ou "IA: <cliente>"
        self.diferenca = historico.executar(diferenca, chave, origem=origem)
        self._primeiro = True
        self.ao_aplicar = ao_aplicar        # I.3: as vistas 3D recebem a diferença (executar, desfazer, refazer)
        self._avisar()

    def _avisar(self) -> None:
        if self.ao_aplicar is not None:
            self.ao_aplicar(self.diferenca)

    def redo(self) -> None:
        if self._primeiro:
            self._primeiro = False
            return
        self.historico.refazer(self.chave)
        self._avisar()

    def undo(self) -> None:
        self.historico.desfazer(self.chave)
        self._avisar()


def comandos_de_dominio(comando) -> int:
    """J.22: quantos `ComandoDominio` há no comando (ou na macro, com os filhos)."""
    if isinstance(comando, ComandoDominio):
        return 1
    return sum(comandos_de_dominio(comando.child(k)) for k in range(comando.childCount()))


class Avisar(QUndoCommand):
    """Marca dentro de uma macro que só avisa (ex.: as vistas 3D remontam depois de editar no painel
    Propriedades). Ponha uma no início com `ao_desfazer` e outra no fim com `ao_refazer`: a macro desfaz
    de trás para a frente, então cada aviso chega depois de todos os passos, nos dois sentidos."""

    def __init__(self, ao_refazer: Callable[[], None] | None = None,
                 ao_desfazer: Callable[[], None] | None = None) -> None:
        super().__init__("")
        self.ao_refazer, self.ao_desfazer = ao_refazer, ao_desfazer

    def redo(self) -> None:
        if self.ao_refazer is not None:
            self.ao_refazer()

    def undo(self) -> None:
        if self.ao_desfazer is not None:
            self.ao_desfazer()
