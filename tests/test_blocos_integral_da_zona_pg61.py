"""PG.61 (24/12/2026, blocos da OBRA-7): a integral da zona comprimida do pilar em vetores. Oráculo: o laço de antes,
ponto a ponto, copiado aqui; igual bit a bit."""
from __future__ import annotations

import math
import random

import numpy as np
import pytest

from estructo.fundacoes.blocos import bielas as bi
from estructo.pilares.contrato import ConcretoArranque, ZonaComprimidaBase


def _integrar_de_antes(sub, sigma, n=24):
    xs, ys = [p[0] for p in sub], [p[1] for p in sub]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    hx, hy = (x1 - x0) / n, (y1 - y0) / n
    F = Sx = Sy = 0.0
    for i in range(n):
        for j in range(n):
            x, y = x0 + (i + 0.5) * hx, y0 + (j + 0.5) * hy
            if bi._dentro(sub, x, y, 0.0):
                f = sigma(x, y) * hx * hy
                F, Sx, Sy = F + f, Sx + f * x, Sy + f * y
    return F, Sx, Sy


def _poligonos():
    rng = random.Random(61)
    fixos = [[(0.0, 0.0), (0.4, 0.0), (0.4, 0.6), (0.0, 0.6)],
             [(0.0, 0.0), (1.0, 0.0), (1.0, 0.25), (0.3, 0.25), (0.3, 1.0), (0.0, 1.0)],       # em L
             [(0.0, 0.0), (0.2, 0.0), (0.2, 0.0), (0.1, 0.3)],                                 # ponto repetido
             [(0.0, 0.0), (1.0, 1.0), (0.0, 1.0)]]                     # a diagonal passa por pontos da grade
    for _ in range(12):
        n = rng.randint(3, 9)
        ang = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
        fixos.append([(rng.uniform(0.2, 0.9) * math.cos(a), rng.uniform(0.2, 0.9) * math.sin(a)) for a in ang])
    return fixos


@pytest.mark.parametrize("fck, eps_c2, n", [(30.0, 0.002, 2.0), (70.0, 0.00242, 1.4376)])
def test_integral_igual_a_ponto_a_ponto(fck, eps_c2, n):
    zona = ZonaComprimidaBase((0.0011, 0.0031, -0.0017), (0.05, -0.03), None, (), (), 0.0, None,
                              ConcretoArranque(fck, 1.4, 0.85, eps_c2, 0.0035, n))
    ref = (0.123, -0.456)

    def um(x, y):
        return float(zona.concreto.tensao(zona.eps(x + ref[0], y + ref[1])))
    for poli in _poligonos():
        novo = bi._integrar(poli, lambda x, y: bi._tensoes_da_zona(zona, x + ref[0], y + ref[1]))
        assert [v.hex() for v in novo] == [float(v).hex() for v in _integrar_de_antes(poli, um)]


def test_dentro_varios_igual_a_dentro():
    grade = np.linspace(-1.0, 1.0, 21)
    x, y = np.repeat(grade, 21), np.tile(grade, 21)
    for poli in _poligonos():
        assert bi._dentro_varios(poli, x, y).tolist() == [bi._dentro(poli, a, b, 0.0) for a, b in zip(x.tolist(), y.tolist())]
