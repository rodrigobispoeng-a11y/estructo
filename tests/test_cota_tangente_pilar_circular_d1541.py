"""D-1541 (10/12/2026, OBRA-1, Térreo): a fôrma do TQS cota o pilar circular (estaca broca Ø25) pela tangente, a 12,5
cm do centro; o quadrado circunscrito do contorno circular entra nas linhas de referência das cotas.

Oráculo à mão: círculo de raio 0,125 m centrado em (2; 1), 48 vértices (o primeiro em 0°): tangentes x = 1,875 e 2,125
(de y 0,875 a 1,125) e y = 0,875 e 1,125. O ponto (1,875; 1,10) medido na direção x cai na tangente; o pilar
retangular (4 vértices) não ganha tangentes.
"""
import math
from types import SimpleNamespace as NS

import pytest

from estructo.tqs import formas_dxf as fd


def _circulo(cx, cy, r, n=48):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def test_tangentes_do_pilar_circular():
    f = NS(tipo="Pilar", contornos=[_circulo(2.0, 1.0, 0.125)])
    linhas = fd._tangentes("pilar P901", f)
    assert len(linhas) == 4 and all(r == "tangente do pilar P901" for r, _ in linhas)
    xs = sorted(s[0][0] for _r, s in linhas if s[0][0] == s[1][0])
    assert xs == pytest.approx([1.875, 2.125])
    coords = fd._coordenadas(linhas, (1.0, 0.0))
    achou, coord, rotulo = fd._referencia((1.875, 1.10), (1.0, 0.0), coords, 0.01)
    assert achou and coord == pytest.approx(1.875) and rotulo == "tangente do pilar P901"


def test_pilar_retangular_sem_tangentes():
    f = NS(tipo="Pilar", contornos=[[(0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)]])
    assert fd._tangentes("pilar P1", f) == []
