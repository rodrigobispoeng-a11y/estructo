"""VI.11z18: o comparador de vigas tira o máximo e o mínimo de cada um dos 13 pontos das combinações NO PONTO, como a
VGESFS/TEV do TQS, e não interpolando a envoltória entre as estações.

A envoltória de máximos é convexa entre as estações onde as combinações se cruzam; a interpolação linear dela fica acima
do máximo verdadeiro (obra-padrão, Tipo V5 vão 2 ponto 5/12, no trecho em que o Mk máx troca de sinal: −0,74 interpolado
contra −1,27 do TQS).

Oráculo à mão: duas combinações ELU lineares de x = 0 a 1: C1 com M = −10 → +10 e C2 com M = +6 → −6.
Envoltória nas estações: máx (6; 10), mín (−10; −6). Em x = 0,25: C1 = −5, C2 = +3 → máx 3, mín −5 (no ponto).
A interpolação da envoltória daria máx 6 + 0,25 × 4 = 7 e mín −10 + 0,25 × 4 = −9. Com γf = 1,4: 3/1,4 e −5/1,4.
"""
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga

C1 = DiagramaViga("ELU1", ELU, (0.0, 1.0), (-10.0, 10.0), (20.0, 20.0), (0.0, 0.0))
C2 = DiagramaViga("ELU2", ELU, (0.0, 1.0), (6.0, -6.0), (-12.0, -12.0), (0.0, 0.0))


def test_maximo_e_minimo_das_combinacoes_no_ponto():
    esf = EsforcoViga("v", SOLVER, (C1, C2))
    assert cv._no_ponto(esf, 0.25, "m", True) == pytest.approx(3.0)
    assert cv._no_ponto(esf, 0.25, "m", False) == pytest.approx(-5.0)
    assert cv._no_ponto(esf, 0.25, "v", True) == pytest.approx(20.0)
    assert cv._no_ponto(esf, 0.25, "v", False) == pytest.approx(-12.0)


def test_sem_diagramas_none():
    assert cv._no_ponto(None, 0.25, "m", True) is None
    assert cv._no_ponto(SimpleNamespace(do_tipo=lambda t: []), 0.25, "m", True) is None
