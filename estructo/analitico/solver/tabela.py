"""Dicionário de tuplas de números guardado numa matriz (PG.57, 23/12/2026, memória do global da OBRA-7). Sem Qt.

Os resultados de um caso (deslocamentos por nó, esforços e deslocamentos locais por barra) eram dicionários de tuplas de
`numpy.float64`: cada número é um objeto de 32 bytes mais a referência de 8 na tupla, e o pórtico da OBRA-7 tem 110 mil
barras × 24 números × 27 casos (principal, enrijecido e VTN). Aqui os mesmos números ficam numa matriz de `float64` (8
bytes cada) e a tupla de uma chave só se faz quando alguém a lê: `tabela[k]` devolve a mesma tupla de antes, com os
mesmos números bit a bit e do mesmo tipo (`numpy.float64` ou `float`). Só leitura: quem altera faz `dict(tabela)`.
As chaves (`Indice`) são partilhadas entre as tabelas com as mesmas chaves na mesma ordem (os casos de um pórtico)."""
from __future__ import annotations

import weakref
from collections.abc import Mapping

import numpy as np

MINIMO = 64                              # dicionário menor que isso fica como está


class Indice(dict):
    """chave → linha da matriz, na ordem das chaves (subclasse só para aceitar referência fraca)."""
    __slots__ = ("__weakref__",)

    def __reduce__(self):
        return (_indice, (tuple(self),))


_INDICES: "weakref.WeakValueDictionary" = weakref.WeakValueDictionary()


def _indice(chaves) -> Indice:
    """O `Indice` de `chaves`, o mesmo objeto enquanto houver uma tabela viva com as mesmas chaves na mesma ordem."""
    chaves = list(chaves)
    marca = (len(chaves), chaves[0], chaves[-1])
    ind = _INDICES.get(marca)
    if ind is None or list(ind) != chaves:
        ind = Indice(zip(chaves, range(len(chaves))))
        _INDICES[marca] = ind
    return ind


class Tabela(Mapping):
    """{chave: tupla de números} sobre uma matriz (`linhas`, uma linha por chave). `puro`: os números saem `float` do
    Python (senão, `numpy.float64`)."""
    __slots__ = ("_i", "_m", "_puro")

    def __init__(self, indice: Indice, linhas: np.ndarray, puro: bool) -> None:
        self._i, self._m, self._puro = indice, linhas, puro

    def __getitem__(self, chave) -> tuple:
        linha = self._m[self._i[chave]]
        return tuple(linha.tolist() if self._puro else linha)

    def get(self, chave, padrao=None):
        k = self._i.get(chave)
        if k is None:
            return padrao
        linha = self._m[k]
        return tuple(linha.tolist() if self._puro else linha)

    def __contains__(self, chave) -> bool:
        return chave in self._i

    def __iter__(self):
        return iter(self._i)

    def __len__(self) -> int:
        return len(self._i)

    def keys(self):
        return self._i.keys()

    def __repr__(self) -> str:
        return repr(dict(self.items()))

    def __reduce__(self):
        # o índice vai como objeto: as tabelas do mesmo pickle continuam a partilhá-lo na volta
        return (Tabela, (self._i, self._m, self._puro))


def de_matriz(chaves, linhas: np.ndarray):
    """PG.59: o `compactar({chave: tuple(linha)})` das linhas (`numpy.float64`) sem fazer as tuplas."""
    chaves = list(chaves)
    if len(chaves) < MINIMO:
        return {c: tuple(v) for c, v in zip(chaves, linhas)}
    indice = _indice(chaves)
    if len(indice) != len(chaves):                # chave repetida: a última vale, como no dicionário
        return compactar({c: tuple(v) for c, v in zip(chaves, linhas)})
    return Tabela(indice, np.array(linhas, dtype=np.float64), False)


def compactar(d):
    """O dicionário como `Tabela` quando todos os valores são tuplas do mesmo tamanho e todos os números do mesmo tipo
    exato, `float` ou `numpy.float64` (a `sum` do Python só compensa `float` exato, por isso o tipo se guarda). Senão
    (ou menor que `MINIMO`), o próprio `d`."""
    if type(d) is not dict or len(d) < MINIMO:
        return d
    valores = list(d.values())
    v0 = valores[0]
    if type(v0) is not tuple or not v0:
        return d
    n, tipo = len(v0), type(v0[0])
    if tipo is not float and tipo is not np.float64:
        return d
    if not all(type(v) is tuple and len(v) == n and all(type(x) is tipo for x in v) for v in valores):
        return d
    return Tabela(_indice(d), np.array(valores, dtype=np.float64), tipo is float)
