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
from itertools import chain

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
    """PG.60: o `compactar({chave: tuple(linha)})` das linhas (`numpy.float64`) sem fazer as tuplas."""
    chaves = list(chaves)
    if len(chaves) < MINIMO:
        return {c: tuple(v) for c, v in zip(chaves, linhas)}
    indice = _indice(chaves)
    if len(indice) != len(chaves):                # chave repetida: a última vale, como no dicionário
        return compactar({c: tuple(v) for c, v in zip(chaves, linhas)})
    return Tabela(indice, np.array(linhas, dtype=np.float64), False)


def combinar(pares):
    """PG.73 (24/12/2026, flechas da OBRA-7): Σ coef·tabela de [(coef, tabela)] direto nas matrizes: c0·x e depois x + c·y na
    ordem dos pares, as mesmas contas da soma tupla a tupla, com o mesmo tipo de número. None quando não são todas `Tabela`
    com as mesmas chaves na mesma ordem, a mesma largura, o mesmo tipo e coeficientes `float`: quem chama soma as tuplas."""
    c0, t0 = pares[0]
    if type(t0) is not Tabela or type(c0) is not float:
        return None
    for c, t in pares[1:]:
        if type(t) is not Tabela or type(c) is not float or t._puro != t0._puro or t._m.shape != t0._m.shape \
                or (t._i is not t0._i and list(t._i) != list(t0._i)):
            return None
    m = c0 * t0._m
    for c, t in pares[1:]:
        m = m + c * t._m
    return Tabela(t0._i, m, t0._puro)


def coluna(d, k: int) -> list:
    """[v[k] de cada chave de `d`, na ordem], com o tipo de número de sempre; da matriz quando `d` é uma `Tabela`."""
    if type(d) is not Tabela:
        return [v[k] for v in d.values()]
    return d._m[:, k].tolist() if d._puro else list(d._m[:, k])


def colunas_de(d, chaves, ks) -> list[list]:
    """Para cada coluna k de `ks`, [d[chave][k] das `chaves`]; da matriz quando `d` é uma `Tabela`."""
    if type(d) is not Tabela:
        linhas = [d[c] for c in chaves]
        return [[v[k] for v in linhas] for k in ks]
    quais = np.fromiter((d._i[c] for c in chaves), dtype=np.intp, count=len(chaves))
    return [d._m[quais, k].tolist() if d._puro else list(d._m[quais, k]) for k in ks]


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
    # PG.73: as mesmas três perguntas (tupla, tamanho e tipo de cada número) sem um gerador do Python por linha
    if set(map(type, valores)) != {tuple} or set(map(len, valores)) != {n} \
            or set(map(type, chain.from_iterable(valores))) != {tipo}:
        return d
    return Tabela(_indice(d), np.array(valores, dtype=np.float64), tipo is float)
