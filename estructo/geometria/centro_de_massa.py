"""O centro de gravidade de um corpo dado pelas faces planas dele (AS.8). Sem Qt.

O volume com sinal pede todas as faces olhando para fora, e quem as monta (prismas, arquivos IFC) nem sempre garante isso. Primeiro se confia no
sentido recebido, se a superfície fecha; senão as faces são viradas pelas arestas em comum: na casca fechada, duas vizinhas percorrem a aresta
em sentidos contrários. Sem nenhum dos dois, o centro é o da caixa do corpo.
"""
from __future__ import annotations

from collections import defaultdict, deque

import numpy as np

FECHA = 1e-3                     # a soma dos vetores de área da casca fechada é zero; em relação à área toda
CASAS = 2                        # do vértice em comum, em mm


def _vetor(f: np.ndarray) -> np.ndarray:
    """O vetor de área do polígono."""
    q = f - f[0]
    return np.cross(q, np.roll(q, -1, 0)).sum(0) / 2


def _momentos(faces) -> tuple[float, np.ndarray]:
    """(volume, volume × centro) com sinal, a partir do primeiro vértice."""
    o = faces[0][0]
    volume, momento = 0.0, np.zeros(3)
    for f in faces:
        q = f - o
        v = np.einsum("ij,ij->i", np.broadcast_to(q[0], (len(q) - 2, 3)), np.cross(q[1:-1], q[2:])) / 6
        volume += float(v.sum())
        momento += (v[:, None] * (q[0] + q[1:-1] + q[2:]) / 4).sum(0)
    return volume, momento


def _cascas(faces) -> list[list[np.ndarray]] | None:
    """As cascas fechadas, na ordem em que as faces vêm: cada uma acaba quando toda aresta tem duas faces. None se alguma não fecha."""
    saida, atual, lados = [], [], defaultdict(int)
    for f in faces:
        atual.append(f)
        k = [tuple(p) for p in (np.round(f, CASAS) + 0.0).tolist()]
        for a, b in zip(k, (*k[1:], k[0])):
            if a != b:
                lados[frozenset((a, b))] += 1
        if len(atual) > 3 and all(n == 2 for n in lados.values()):
            saida.append(atual)
            atual, lados = [], defaultdict(int)
    return None if atual else saida


def _viradas(casca) -> list[np.ndarray] | None:
    """As faces com o mesmo sentido, propagado pelas arestas; None se uma aresta pede os dois."""
    chaves = [[tuple(p) for p in (np.round(f, CASAS) + 0.0).tolist()] for f in casca]
    donas = defaultdict(list)
    for i, k in enumerate(chaves):
        for a, b in zip(k, (*k[1:], k[0])):
            if a != b:
                donas[frozenset((a, b))].append((i, (a, b)))
    vizinhas = defaultdict(list)
    for (i, x), (j, y) in donas.values():
        vizinhas[i].append((j, x == y))
        vizinhas[j].append((i, x == y))
    sinal, fila = {0: 1}, deque([0])
    while fila:
        i = fila.popleft()
        for j, contra in vizinhas[i]:
            s = -sinal[i] if contra else sinal[i]
            if j not in sinal:
                sinal[j] = s
                fila.append(j)
            elif sinal[j] != s:
                return None
    return [f if sinal.get(i, 1) > 0 else f[::-1] for i, f in enumerate(casca)]


def centro(faces, vazios=()) -> tuple[np.ndarray, float]:
    """(centro, volume). `vazios`: [(índice da face, contorno)], as bocas de tubo e os furos que ficam dentro da face. Volume 0: a superfície não
    fecha e o centro é o da caixa."""
    faces = [np.asarray(f, float) for f in faces if len(f) > 2]
    bocas = []
    for k, v in vazios:
        v = np.asarray(v, float)
        bocas.append(v[::-1] if float(_vetor(v) @ _vetor(faces[k])) > 0 else v)      # ao contrário da face: tira a área dela
    todas = [*faces, *bocas]
    vetores = np.array([_vetor(f) for f in todas])
    if np.linalg.norm(vetores.sum(0)) <= FECHA * float(np.linalg.norm(vetores, axis=1).sum()):
        # soma zero não basta: num prisma com as duas tampas para o mesmo lado ela não é zero, mas um lado par trocado a zera; a casca confere
        volume, momento = _momentos(todas)
        confere = _cascas(faces) if not bocas else None
        if abs(volume) > 1e-6 and (confere is None or _iguais(volume, confere)):
            return todas[0][0] + momento / volume, abs(volume)
    cascas = _cascas(todas)
    if cascas:
        partes = [_viradas(c) for c in cascas]
        if all(p is not None for p in partes):
            soma, peso = np.zeros(3), 0.0
            for p in partes:
                volume, momento = _momentos(p)
                if abs(volume) > 1e-9:
                    soma += abs(volume) * (p[0][0] + momento / volume)
                    peso += abs(volume)
            if peso > 1e-6:
                return soma / peso, peso
    p = np.vstack(faces)
    return (p.min(0) + p.max(0)) / 2, 0.0


def _iguais(volume: float, cascas) -> bool:
    partes = [_viradas(c) for c in cascas]
    if any(p is None for p in partes):
        return True
    return abs(abs(volume) - sum(abs(_momentos(p)[0]) for p in partes)) < 1e-3 * abs(volume)
