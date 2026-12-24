"""Arestas de uma peça prismática por trechos, vistas de lado e de cima (PRE.4b). Sem Qt.

Cada trecho tem a seção num polígono (u, v), com u para a esquerda e v para cima de quem olha no sentido da peça. A vista
lateral olha da direita (u crescente entra na folha) e a superior, de cima (v decrescente entra na folha). A aresta que outra
parte da peça encobre sai tracejada (NBR 8403).
"""
from __future__ import annotations

import itertools
import math

TOL = 1e-4                       # m
PASSO = 1e-6                     # m, de cada lado de um nível
QUINA = math.radians(25.0)       # giro mínimo do contorno para haver aresta (a seção circular não tem)


def _olhar(pontos, eixo: str) -> list[tuple[float, float]]:
    """O contorno em (posição na vista, profundidade a partir de quem olha)."""
    return [(v, u) if eixo == "v" else (u, -v) for u, v in pontos]


def _quinas(pontos) -> list[tuple[float, float]]:
    saida = []
    for p, q, r in zip([pontos[-1], *pontos], pontos, [*pontos[1:], pontos[0]]):
        giro = math.atan2(r[1] - q[1], r[0] - q[0]) - math.atan2(q[1] - p[1], q[0] - p[0])
        if abs(math.remainder(giro, math.tau)) > QUINA:
            saida.append(q)
    return saida


def _cortes(pontos, c: float) -> list[float]:
    """As profundidades em que a linha de visada na posição `c` entra e sai da seção, da frente para trás."""
    return sorted(a[1] + (b[1] - a[1]) * (c - a[0]) / (b[0] - a[0])
                  for a, b in zip(pontos, [*pontos[1:], pontos[0]]) if (a[0] - c) * (b[0] - c) < 0.0)


def niveis(pontos, eixo: str) -> dict[float, bool]:
    """Posição de cada aresta longitudinal dentro da vista → visível. As do contorno da vista ficam de fora."""
    p = _olhar(pontos, eixo)
    menor, maior = min(x for x, _d in p), max(x for x, _d in p)
    saida: dict[float, bool] = {}
    for c, d in _quinas(p):
        if c - menor < TOL or maior - c < TOL:
            continue
        frente = [f[0] for lado in (-PASSO, PASSO) if (f := _cortes(p, c + lado))]
        chave = next((x for x in saida if abs(x - c) < TOL), c)
        saida[chave] = saida.get(chave, False) or any(abs(f - d) < TOL for f in frente)
    return saida


def degraus(antes, depois, eixo: str) -> list[tuple[float, float, bool]]:
    """(de, até, visível) das arestas transversais no encontro de dois trechos, dentro do contorno das duas vistas."""
    a, b = _olhar(antes, eixo), _olhar(depois, eixo)
    de = max(min(x for x, _d in a), min(x for x, _d in b))
    ate = min(max(x for x, _d in a), max(x for x, _d in b))
    cs = [de]
    for c in sorted(x for x, _d in (*a, *b) if de < x < ate):
        if c - cs[-1] > TOL:
            cs.append(c)
    if ate - cs[-1] > TOL:
        cs.append(ate)
    saida: list[tuple[float, float, bool]] = []
    for c0, c1 in itertools.pairwise(cs):
        fa, fb = _cortes(a, (c0 + c1) / 2), _cortes(b, (c0 + c1) / 2)
        if len(fa) == len(fb) and all(abs(x - y) < TOL for x, y in zip(fa, fb)):
            continue
        visivel = bool(fa and fb) and abs(fa[0] - fb[0]) > TOL
        if saida and saida[-1][2] == visivel and abs(saida[-1][1] - c0) < TOL:
            saida[-1] = (saida[-1][0], c1, visivel)
        else:
            saida.append((c0, c1, visivel))
    return saida
