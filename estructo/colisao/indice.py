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



def pares_entre(capsulas, grupo_a, folga: float = 0.0) -> list[tuple[int, int]]:
    """RR.5 (15/12/2026): os pares de `pares_candidatos` com uma cápsula de cada lado (`grupo_a`: índices de um lado),
    sem enumerar os pares do mesmo lado (cabos × passiva: poucas cápsulas de um lado, dezenas de milhares do outro).
    Cada cápsula do grupo contra as caixas do outro lado de uma vez (numpy); as caixas são as mesmas de `_caixa` e a
    comparação a mesma de `_tocam`: a mesma saída que filtrar `pares_candidatos` (i < j, ordenada)."""
    import numpy as np
    a_lado = sorted(set(grupo_a))
    marca = set(a_lado)
    b_ids = [i for i in range(len(capsulas)) if i not in marca]
    if not a_lado or not b_ids:
        return []
    cxs = [_caixa(c, folga) for c in capsulas]
    cb = np.array([cxs[j] for j in b_ids], dtype=float)
    bj = np.array(b_ids)
    ca = np.array([cxs[i] for i in a_lado], dtype=float)
    ai = np.array(a_lado)
    saida = []
    # em blocos de cápsulas vizinhas (as de uma cordoalha vêm em sequência): as do outro lado que tocam a caixa do
    # bloco (condição necessária) e, delas, as que tocam cada cápsula do bloco
    for k in range(0, len(a_lado), 64):
        bloco = ca[k:k + 64]
        lo, hi = bloco[:, :3].min(axis=0), bloco[:, 3:].max(axis=0)
        perto = ((cb[:, 0] <= hi[0]) & (lo[0] <= cb[:, 3]) & (cb[:, 1] <= hi[1]) & (lo[1] <= cb[:, 4])
                 & (cb[:, 2] <= hi[2]) & (lo[2] <= cb[:, 5]))
        if not perto.any():
            continue
        c2, j2 = cb[perto], bj[perto]
        toca = np.ones((len(bloco), len(c2)), dtype=bool)
        for e in range(3):
            toca &= (c2[None, :, e] <= bloco[:, None, e + 3]) & (bloco[:, None, e] <= c2[None, :, e + 3])
        ii, jj = np.nonzero(toca)
        for i, j in zip(ai[k:k + 64][ii].tolist(), j2[jj].tolist(), strict=True):
            saida.append((i, j) if i < j else (j, i))
    return sorted(saida)
