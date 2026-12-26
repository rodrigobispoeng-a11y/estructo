"""Distância exata entre dois segmentos de reta no espaço (P.4a).

Método dos parâmetros fechados por recorte em [0, 1] (Ericson, *Real-Time Collision Detection*, 2005, seção 5.1.9,
"Closest points of two line segments"). Sem Qt.
"""
from __future__ import annotations

import math

_EPS = 1e-15


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _em(p, d, t):
    return (p[0] + d[0] * t, p[1] + d[1] * t, p[2] + d[2] * t)


def _limitar(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def segmentos(p1, q1, p2, q2) -> tuple[float, tuple, tuple]:
    """(distância, ponto mais próximo no 1º, ponto mais próximo no 2º) entre os segmentos p1q1 e p2q2."""
    d1, d2, r = _sub(q1, p1), _sub(q2, p2), _sub(p1, p2)
    a, e, f = _dot(d1, d1), _dot(d2, d2), _dot(d2, r)
    if a <= _EPS and e <= _EPS:
        s = t = 0.0
    elif a <= _EPS:
        s, t = 0.0, _limitar(f / e)
    else:
        c = _dot(d1, r)
        if e <= _EPS:
            t, s = 0.0, _limitar(-c / a)
        else:
            b = _dot(d1, d2)
            den = a * e - b * b
            s = _limitar((b * f - c * e) / den) if den > _EPS * a * e else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, _limitar(-c / a)
            elif t > 1.0:
                t, s = 1.0, _limitar((b - c) / a)
    c1, c2 = _em(p1, d1, s), _em(p2, d2, t)
    return math.dist(c1, c2), c1, c2
