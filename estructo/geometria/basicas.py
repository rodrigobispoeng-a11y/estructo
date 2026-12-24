"""Contas de geometria plana usadas em várias partes do programa, uma cópia só (revisão do código, 24/12/2026). Sem
dependências, para qualquer módulo poder importar."""
from __future__ import annotations

import math


def distancia_ao_trecho(p, a, b) -> float:
    """Distância do ponto `p` ao trecho a–b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    m2 = dx * dx + dy * dy
    t = 0.0 if m2 <= 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / m2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def ponto_no_poligono(p, poligono) -> bool:
    """Ponto dentro do polígono (paridade dos cruzamentos)."""
    x, y = p
    dentro = False
    n = len(poligono)
    for k in range(n):
        (x0, y0), (x1, y1) = poligono[k], poligono[(k + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            dentro = not dentro
    return dentro


def trechos_cruzam(a, b, c, d) -> bool:
    """Os trechos ab e cd se cruzam no interior dos dois?"""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return lado(a, b, c) * lado(a, b, d) < 0 and lado(c, d, a) * lado(c, d, b) < 0


def caixa(pontos) -> tuple[float, float, float, float]:
    """(x mín., y mín., x máx., y máx.) dos pontos."""
    xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
    return min(xs), min(ys), max(xs), max(ys)


def ponto_na_abscissa(pontos, s: float) -> tuple[float, float]:
    """Ponto da polilinha na abscissa s, presa às pontas."""
    falta = max(s, 0.0)
    for a, b in zip(pontos, pontos[1:]):
        L = math.dist(a, b)
        if L >= falta and L > 0:
            t = falta / L
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        falta -= L
    return tuple(pontos[-1])


def trecho_mais_longo(pts) -> int:
    """Índice do trecho mais longo da polilinha; no empate, o mais perto do meio."""
    comp = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    return max(range(len(comp)), key=lambda k: (comp[k], -abs(k - (len(comp) - 1) / 2)))


def anel_aberto(anel) -> list[tuple[float, ...]]:
    """Anel sem o último ponto repetido (contorno fechado)."""
    pts = [tuple(map(float, p)) for p in anel]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts
