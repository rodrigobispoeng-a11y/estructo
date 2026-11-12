"""Índice espacial das cápsulas (P.4a, PLANEJAMENTO 12.1): árvore de caixas alinhadas (BVH) por divisão na mediana
do maior eixo. Devolve os pares cujas caixas, inchadas pelo raio e pela folga, se tocam; a distância exata decide
depois. Sem Qt.
"""
from __future__ import annotations

FOLHA = 8


def _caixa(c, folga: float) -> tuple:
    r = c.raio + folga / 2.0
    return tuple(min(c.a[k], c.b[k]) - r for k in range(3)) + tuple(max(c.a[k], c.b[k]) + r for k in range(3))


def _uniao(cxs) -> tuple:
    return tuple(min(c[k] for c in cxs) for k in range(3)) + tuple(max(c[k + 3] for c in cxs) for k in range(3))


def _tocam(a, b) -> bool:
    return all(a[k] <= b[k + 3] and b[k] <= a[k + 3] for k in range(3))


class _No:
    __slots__ = ("caixa", "itens", "esq", "dir")

    def __init__(self, caixa, itens=None, esq=None, dir=None):
        self.caixa, self.itens, self.esq, self.dir = caixa, itens, esq, dir


def _montar(ids, cxs) -> _No:
    caixa = _uniao([cxs[i] for i in ids])
    if len(ids) <= FOLHA:
        return _No(caixa, itens=ids)
    eixo = max(range(3), key=lambda k: caixa[k + 3] - caixa[k])
    ids = sorted(ids, key=lambda i: cxs[i][eixo] + cxs[i][eixo + 3])
    meio = len(ids) // 2
    return _No(caixa, esq=_montar(ids[:meio], cxs), dir=_montar(ids[meio:], cxs))


def pares_candidatos(capsulas, folga: float = 0.0) -> list[tuple[int, int]]:
    """Pares (i, j), i < j, de cápsulas cujas caixas inchadas se tocam (folga em m somada à soma dos raios)."""
    if len(capsulas) < 2:
        return []
    cxs = [_caixa(c, folga) for c in capsulas]
    raiz = _montar(list(range(len(capsulas))), cxs)
    saida: set = set()
    pilha = [(raiz, raiz)]
    while pilha:
        a, b = pilha.pop()
        if not _tocam(a.caixa, b.caixa):
            continue
        if a.itens is not None and b.itens is not None:
            for i in a.itens:
                for j in b.itens:
                    if i < j and _tocam(cxs[i], cxs[j]):
                        saida.add((i, j))
                    elif j < i and a is not b and _tocam(cxs[i], cxs[j]):
                        saida.add((j, i))
        elif a.itens is not None:
            pilha += [(a, b.esq), (a, b.dir)]
        elif b.itens is not None:
            pilha += [(a.esq, b), (a.dir, b)]
        elif a is b:
            pilha += [(a.esq, a.esq), (a.dir, a.dir), (a.esq, a.dir)]
        else:
            pilha += [(a.esq, b.esq), (a.esq, b.dir), (a.dir, b.esq), (a.dir, b.dir)]
    return sorted(saida)
