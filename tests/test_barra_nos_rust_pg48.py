"""PG.48: os nós da barra do método geral (`_BarraObliqua.estado`) avaliados de uma vez no núcleo dão, bit a bit, o
mesmo resultado da barra (deslocamentos, momentos, curvaturas, nó crítico) e as mesmas recusas que o laço em Python."""
from __future__ import annotations

import os
import random

import numpy as np
import pytest

from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.geometria import nucleo
from estructo.pilares import metodo_geral_obliquo as mg

pytestmark = pytest.mark.skipif(
    nucleo.lacos_lei() is None and not os.environ.get("ESTRUCTO_EXIGIR_NUCLEO"),
    reason="núcleo compilado ausente (a barra fica no Python)")


def _rodar(secao, n, fl, nucleo_ligado, **kw):
    lei = mg.LeiSecao2D(secao, n, fluencia_ef=fl)
    if not nucleo_ligado:
        lei.__dict__["_nucleo"] = None
    try:
        r = mg.analisar_barra_obliqua(lei, n=n, **kw)
    except mg.ForaDoDominio as e:
        return ("recusa", str(e))
    return tuple(np.asarray(getattr(r, c)).tobytes() for c in ("x", "v", "w", "mx", "my", "phi_x", "phi_y")) + (
        r.i_max, r.m_max)


def test_barra_igual_ao_python():
    rnd = random.Random(48)
    s1 = SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, [Barra(x, y, 16.0) for x in (-0.06, 0.06)
                                                              for y in (-0.21, 0.0, 0.21)])
    s2 = SecaoConcreto.retangular(Concreto(40.0), 0.25, 0.25, [Barra(x, y, 12.5) for x in (-0.09, 0.09)
                                                                for y in (-0.09, 0.09)])
    recusas = 0
    for s in (s1, s2):
        for _ in range(6):
            n = rnd.uniform(200.0, 1400.0)
            fl = rnd.choice((0.0, 1.0))
            kw = dict(comprimento=rnd.uniform(3.0, 7.0), mx_base=rnd.uniform(-60, 60), mx_topo=rnd.uniform(-60, 60),
                      my_base=rnd.uniform(-25, 25), my_topo=rnd.uniform(-25, 25),
                      imperfeicao_v=rnd.uniform(0, 0.02), imperfeicao_w=rnd.uniform(0, 0.02), n_elementos=16)
            a, b = _rodar(s, n, fl, True, **kw), _rodar(s, n, fl, False, **kw)
            assert a == b
            recusas += a[0] == "recusa"
    assert recusas < 12
