"""Item 8 do 3º ranking de desempenho (13/12/2026, gravar e cópia de recuperação da obra grande): `dataclasses.asdict`
mais rápido, só para virar JSON. Sem Qt.

O Ctrl+S e a cópia de recuperação passam o projeto inteiro (fora os documentos de desenho, que têm o texto guardado,
IU.F35/IU.F37) por `asdict` e depois por `json.dumps`. Na OBRA-7 são 1,4 milhão de chamadas internas do `asdict`
genérico (0,45 s), que pergunta a cada valor se ele é dataclass, lista, tupla ou dicionário. Aqui cada classe de
dataclass ganha uma função gerada uma vez, que lê os campos na ordem de `fields()`; os valores de tipo simples (texto,
número, booleano, None) passam direto, como no `asdict`.

O JSON é o mesmo, byte a byte: mesmas chaves na mesma ordem e mesmos valores. Diferenças que o JSON não vê: tuplas e
listas de subclasse saem como tupla e lista comuns, e um valor que não é dataclass nem contêiner vai sem a cópia
profunda que o `asdict` faz (o resultado só serve para virar texto na hora; não guardar nem mudar).
"""
from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import Any

_SIMPLES = frozenset({str, int, float, bool, type(None), bytes, complex})
_POR_TIPO: dict[type, Callable[[Any], Any]] = {}


def como_dicionario(obj: Any) -> Any:
    """O mesmo que `dataclasses.asdict(obj)` para virar JSON (ver o módulo)."""
    t = type(obj)
    if t in _SIMPLES:
        return obj
    f = _POR_TIPO.get(t)
    if f is None:
        f = _registrar(t)
    return f(obj)


def _lista(v):
    for x in v:
        if type(x) not in _SIMPLES:
            return [x if type(x) in _SIMPLES else como_dicionario(x) for x in v]
    return v                                # só valores simples: a própria lista (o JSON é o mesmo)


def _tupla(v):
    for x in v:
        if type(x) not in _SIMPLES:
            return tuple(x if type(x) in _SIMPLES else como_dicionario(x) for x in v)
    return v


def _dicionario(v):
    return {(k if type(k) in _SIMPLES else como_dicionario(k)): (x if type(x) in _SIMPLES else como_dicionario(x))
            for k, x in v.items()}


def _como_esta(v):
    return v


def _registrar(t: type) -> Callable[[Any], Any]:
    if dataclasses.is_dataclass(t):
        f = _gerar(t)
    elif issubclass(t, list):
        f = _lista
    elif issubclass(t, tuple):
        f = _tupla
    elif issubclass(t, dict):
        f = _dicionario
    else:
        f = _como_esta
    _POR_TIPO[t] = f
    return f


def _gerar(cls: type) -> Callable[[Any], Any]:
    """`def f(o)` que monta o dicionário dos campos de `cls` na ordem de `fields()`."""
    nomes = [c.name for c in dataclasses.fields(cls)]
    linhas = ["def f(o):"]
    for k, nome in enumerate(nomes):
        linhas.append(f"    v{k} = o.{nome}" if nome.isidentifier() and not nome.startswith("__")
                      else f"    v{k} = getattr(o, {nome!r})")
    itens = ", ".join(f"{nome!r}: (v{k} if type(v{k}) in S else R(v{k}))" for k, nome in enumerate(nomes))
    linhas.append(f"    return {{{itens}}}")
    ambiente = {"S": _SIMPLES, "R": como_dicionario}
    exec("\n".join(linhas), ambiente)       # noqa: S102 (código gerado só dos nomes dos campos da classe)
    return ambiente["f"]
