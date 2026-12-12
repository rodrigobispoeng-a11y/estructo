"""Assinatura rasa de objetos do modelo, para guardar contas pelo valor entre comandos (MS.3, 11/12/2026, modelador
sem travar). Sem Qt.

A assinatura de um objeto é a tupla dos valores dos campos (menos `revisao`, que `marcar_revisao` troca a cada comando)
mais uma cópia rasa de cada lista e de cada dicionário que é valor de campo. Duas assinaturas iguais (`==`) = mesmos
valores para quem lê o objeto, com a mesma premissa do `comandos._retrato` (I4): toda alteração do modelo passa pelos
comandos de domínio, e `comandos.aplicar` grava no elemento alterado uma cópia funda de cada campo (lista nova), de modo
que uma mudança lá dentro aparece como lista diferente. Uma conta guardada pela assinatura dá o mesmo resultado que
refazê-la, porque a comparação é pelo valor (não pela identidade): o resultado guardado só volta quando os valores lidos
são iguais."""
from __future__ import annotations

from dataclasses import fields
from operator import attrgetter
from typing import Any, Callable

_LEITORES: dict[type, Callable[[Any], tuple]] = {}


def leitor(classe: type) -> Callable[[Any], tuple]:
    """Os valores dos campos (menos `revisao`) de um objeto da classe, numa tupla, lidos em C (`attrgetter`)."""
    ler = _LEITORES.get(classe)
    if ler is None:
        nomes = tuple(f.name for f in fields(classe) if f.name != "revisao")
        if len(nomes) > 1:
            ler = attrgetter(*nomes)
        elif nomes:
            um = attrgetter(nomes[0])
            ler = lambda obj: (um(obj),)        # noqa: E731
        else:
            ler = lambda obj: ()                # noqa: E731
        _LEITORES[classe] = ler
    return ler


def assinatura(obj) -> tuple:
    """(classe, valores dos campos, cópias rasas das listas e dicionários dos campos)."""
    classe = type(obj)
    valores = (_LEITORES.get(classe) or leitor(classe))(obj)
    return classe, valores, tuple([tuple(v) if type(v) is list else tuple(v.items()) for v in valores
                                   if type(v) is list or type(v) is dict])


def assinaturas(objetos) -> tuple:
    return tuple(map(assinatura, objetos))


def escalares(obj) -> tuple:
    """Os valores dos campos que não são lista nem dicionário (os do próprio objeto, sem os elementos de dentro)."""
    classe = type(obj)
    return (classe, tuple(v for v in (_LEITORES.get(classe) or leitor(classe))(obj)
                          if type(v) is not list and type(v) is not dict))


class MemoPeloValor:
    """Resultados guardados por lugar (ex.: o id da planta) e pela chave de valor do que a conta leu: os dois últimos
    valores de cada lugar, para o desfazer e o refazer (que voltam ao valor de antes) acharem a conta pronta. A chave
    é conferida por `==`: o resultado só volta para os mesmos valores."""

    def __init__(self, por_lugar: int = 2, maximo: int = 200_000) -> None:
        self._dados: dict = {}
        self._por_lugar = por_lugar
        self._maximo = maximo

    def achar(self, lugar, chave):
        """(True, resultado) se a chave já foi vista neste lugar; senão (False, None)."""
        guardados = self._dados.get(lugar, ())
        for k, (guardada, resultado) in enumerate(guardados):
            if guardada == chave:
                if k:                       # o achado passa à frente: o mais antigo é o que sai
                    self._dados[lugar] = (guardados[k],) + guardados[:k] + guardados[k + 1:]
                return True, resultado
        return False, None

    def guardar(self, lugar, chave, resultado) -> None:
        if len(self._dados) >= self._maximo:
            self._dados.clear()
        anteriores = self._dados.get(lugar, ())
        self._dados[lugar] = ((chave, resultado),) + anteriores[: self._por_lugar - 1]

    def esquecer(self, manter=None) -> None:
        """Esvazia (ou só tira os lugares fora de `manter`)."""
        if manter is None:
            self._dados.clear()
        else:
            for lugar in [x for x in self._dados if x not in manter]:
                del self._dados[lugar]

    def __len__(self) -> int:
        return len(self._dados)
