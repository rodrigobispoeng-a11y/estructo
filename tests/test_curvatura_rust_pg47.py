"""PG.47: a curvatura da lei da seção (`LeiSecao2D._curvatura` com plano inicial) no núcleo compilado dá, bit a bit,
o mesmo plano, a mesma flexibilidade e as mesmas recusas que a conta em Python."""
from __future__ import annotations

import os
import pickle
import random

import numpy as np
import pytest

from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao
from estructo.concreto.secao.materiais import Concreto
from estructo.geometria import nucleo
from estructo.pilares import metodo_geral_obliquo as mg

pytestmark = pytest.mark.skipif(
    nucleo.lacos_lei() is None and not os.environ.get("ESTRUCTO_EXIGIR_NUCLEO"),
    reason="núcleo compilado ausente (a curvatura fica no Python)")


def _secoes():
    yield SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, [Barra(x, y, 16.0) for x in (-0.06, 0.06)
                                                               for y in (-0.21, 0.0, 0.21)])
    yield SecaoConcreto.retangular(Concreto(40.0), 0.3, 0.3, [Barra(x, y, 20.0) for x in (-0.11, 0.11)
                                                               for y in (-0.11, 0.0, 0.11)])
    yield SecaoConcreto.retangular(Concreto(25.0), 0.14, 0.9, [Barra(x, y, 12.5) for x in (-0.04, 0.04)
                                                                for y in np.linspace(-0.4, 0.4, 9)])


def _bits(r):
    if r is None:
        return None
    phi, flex, plano = r
    return (phi.tobytes(), flex.tobytes(), np.array([plano.e0, plano.phi_x, plano.phi_y]).tobytes(),
            type(plano.e0), phi.dtype, flex.shape)


def test_ponte_confere_o_numpy():
    assert nucleo.lacos_lei() is not None


def test_curvatura_igual_ao_python():
    rnd = random.Random(47)
    usados = 0
    for s in _secoes():
        for n in (200.0, 900.0, 1800.0):
            for fl in (0.0, 1.2):
                lei = mg.LeiSecao2D(s, n, fluencia_ef=fl)
                ref = mg.LeiSecao2D(s, n, fluencia_ef=fl)
                ref.__dict__["_nucleo"] = None                 # força a conta em Python
                for _ in range(40):
                    mx, my = rnd.uniform(-250, 250), rnd.uniform(-90, 90)
                    base = ref._curvatura(mx * 0.9, my * 0.9, None)
                    ini = base[2] if base is not None else PlanoDeformacao(
                        rnd.uniform(0, 1e-3), rnd.uniform(-5e-3, 5e-3), rnd.uniform(-5e-3, 5e-3))
                    a, b = lei._curvatura(mx, my, ini), ref._curvatura(mx, my, ini)
                    assert _bits(a) == _bits(b)
                    usados += a is not None
                assert lei.__dict__["_nucleo"] is not None
                pickle.loads(pickle.dumps(lei))
    assert usados > 100
