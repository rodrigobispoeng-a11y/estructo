"""MT.1: Cholesky multifrontal da tangente das ligações metálicas. Sem Qt; numpy e scipy.

O método é o de Duff e Reid (1983) nos blocos da dissecção aninhada: cada folha e cada separador é uma matriz densa, fatorada pelo LAPACK, e o que ela
deixa para os seguintes soma-se à do pai. O padrão da matriz é fixo durante a análise, então a parte simbólica é feita uma vez. Serve à matriz simétrica
definida positiva; nas outras, `fatorar` devolve None.
"""
from __future__ import annotations

import numpy as np
from scipy.linalg.blas import dgemv, dsyrk, dtrsm, dtrsv
from scipy.linalg.lapack import dpotrf


class Frentes:
    """A parte simbólica. `ind` e `ptr`: o padrão CSC, simétrico e inteiro; `blocos`: o começo de cada bloco de colunas, em ordem de eliminação, e o fim."""

    def __init__(self, ind: np.ndarray, ptr: np.ndarray, blocos: np.ndarray) -> None:
        self.n = len(ptr) - 1
        self.faixas = [(int(a), int(b)) for a, b in zip(blocos, blocos[1:]) if b > a]
        col = np.repeat(np.arange(self.n), np.diff(ptr))
        onde = np.zeros(self.n, int)
        self.linhas: list[np.ndarray] = []                       # abaixo do bloco, na numeração da matriz
        self.entradas, self.filhos = [], [[] for _ in self.faixas]
        fim = np.array([b for _a, b in self.faixas])
        for k, (a, b) in enumerate(self.faixas):
            t = slice(ptr[a], ptr[b])
            fora = [ind[t][ind[t] >= b], *(self.linhas[f][self.linhas[f] >= b] for f in self.filhos[k])]
            linhas = np.unique(np.concatenate(fora))
            self.linhas.append(linhas)
            onde[a:b] = np.arange(b - a)
            onde[linhas] = np.arange(b - a, b - a + len(linhas))
            n = b - a + len(linhas)
            quais = np.flatnonzero(ind[t] >= col[t]) + ptr[a]
            self.entradas.append((quais, onde[ind[quais]] + n * (col[quais] - a)))       # em colunas, como o LAPACK
            self.filhos[k] = [(f, _trechos(onde[self.linhas[f]])) for f in self.filhos[k]]
            if len(linhas):
                self.filhos[int(np.searchsorted(fim, linhas[0], side="right"))].append(k)

    def fatorar(self, v: np.ndarray) -> "Fator | None":
        """`v`: os valores da matriz, na ordem de `ind`."""
        partes, sobra, folha = [], {}, np.empty(max(b - a + len(x) for (a, b), x in zip(self.faixas, self.linhas)) ** 2)
        for k, (a, b) in enumerate(self.faixas):
            m, n = b - a, b - a + len(self.linhas[k])
            F = folha[:n * n]                                    # tudo o que sai dela é cópia
            F.fill(0.0)
            quais, pos = self.entradas[k]
            F[pos] = v[quais]
            F = F.reshape(n, n, order="F")
            for f, trechos in self.filhos[k]:
                U = sobra.pop(f)
                for i, (d0, d1, p0) in enumerate(trechos):
                    for e0, e1, q0 in trechos[i:]:
                        F[q0:q0 + e1 - e0, p0:p0 + d1 - d0] += U[e0:e1, d0:d1]
            L, erro = dpotrf(F[:m, :m], lower=1, clean=1, overwrite_a=0)
            if erro:
                return None
            B = None
            if n > m:
                B = dtrsm(1.0, L, F[m:, :m], side=1, lower=1, trans_a=1)
                sobra[k] = dsyrk(-1.0, B, beta=1.0, c=F[m:, m:], lower=1, overwrite_c=0)
            partes.append((a, b, self.linhas[k], L, B))
        return Fator(partes)


def _trechos(pos: np.ndarray) -> list[tuple[int, int, int]]:
    """Os pedaços seguidos de `pos`: (de, até, onde o primeiro cai)."""
    cortes = np.flatnonzero(np.diff(pos) != 1) + 1
    return [(int(a), int(b), int(pos[a])) for a, b in zip((0, *cortes), (*cortes, len(pos)))]


class Fator:
    def __init__(self, partes: list) -> None:
        self.partes = partes

    def solve(self, r: np.ndarray) -> np.ndarray:
        x = r.copy()
        for a, b, linhas, L, B in self.partes:
            x[a:b] = y = dtrsv(L, x[a:b], lower=1)
            if B is not None:
                x[linhas] -= dgemv(1.0, B, y)
        for a, b, linhas, L, B in reversed(self.partes):
            y = x[a:b] if B is None else x[a:b] - dgemv(1.0, B, x[linhas], trans=1)
            x[a:b] = dtrsv(L, y, lower=1, trans=1)
        return x
