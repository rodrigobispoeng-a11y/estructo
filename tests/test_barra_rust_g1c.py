"""G1c: a barra do método geral inteira no núcleo (`BarraNucleo`: estado, jacobiano, Newton com busca linear,
continuação com o sinal do determinante e a curvatura sem plano inicial) dá, bit a bit, o mesmo resultado e as
mesmas recusas que a barra em Python (`_BarraObliqua`) com a lei em Python."""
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
    nucleo.lacos_barra() is None and not os.environ.get("ESTRUCTO_EXIGIR_NUCLEO"),
    reason="núcleo compilado ausente (a barra fica no Python)")


def _rodar(secao, n, fl, nucleo_ligado, **kw):
    lei = mg.LeiSecao2D(secao, n, fluencia_ef=fl)
    if not nucleo_ligado:
        lei.__dict__["_nucleo"] = None
    try:
        r = mg.analisar_barra_obliqua(lei, n=n, **kw)
    except (mg.ForaDoDominio, ValueError) as e:
        return (type(e).__name__, str(e))
    return tuple(np.asarray(getattr(r, c)).tobytes() for c in ("x", "v", "w", "mx", "my", "phi_x", "phi_y")) + (
        r.i_max, r.m_max)


def _secoes():
    return (
        SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, [Barra(x, y, 16.0) for x in (-0.06, 0.06)
                                                            for y in (-0.21, 0.0, 0.21)]),
        SecaoConcreto.retangular(Concreto(40.0), 0.25, 0.25, [Barra(x, y, 12.5) for x in (-0.09, 0.09)
                                                              for y in (-0.09, 0.09)]),
        # assimétrica: a curvatura na carga nula sai do plano uniforme (sem a reserva em Python do nó)
        SecaoConcreto.retangular(Concreto(25.0), 0.19, 0.6, [Barra(-0.055, y, 10.0) for y in (-0.25, 0.25)]
                                 + [Barra(0.055, y, 20.0) for y in (-0.25, 0.0, 0.25)]),
    )


def test_barra_inteira_igual_ao_python(monkeypatch):
    usadas = []
    original = mg._barra_no_nucleo

    def contar(*a):
        r = original(*a)
        usadas.append(r is not None)
        return r

    monkeypatch.setattr(mg, "_barra_no_nucleo", contar)
    rnd = random.Random(1214)
    recusas = 0
    casos = 0
    for s in _secoes():
        for _ in range(7):
            n = rnd.uniform(150.0, 1600.0)
            fl = rnd.choice((0.0, 1.0, 2.0))
            kw = {"comprimento": rnd.uniform(3.0, 8.0), "mx_base": rnd.uniform(-70, 70), "mx_topo": rnd.uniform(-70, 70),
                      "my_base": rnd.uniform(-30, 30), "my_topo": rnd.uniform(-30, 30),
                      "imperfeicao_v": rnd.uniform(0, 0.02), "imperfeicao_w": rnd.uniform(0, 0.02),
                      "n_elementos": rnd.choice((8, 16, 32))}
            usadas.clear()
            a = _rodar(s, n, fl, True, **kw)
            com_nucleo = list(usadas)
            b = _rodar(s, n, fl, False, **kw)
            assert a == b
            casos += 1
            recusas += isinstance(a[0], str)
            assert com_nucleo == [True] or isinstance(a[0], str)
    assert 0 < recusas < casos             # os dois desfechos foram exercitados


def test_curvatura_sem_plano_inicial_igual_ao_python():
    s = _secoes()[0]
    rnd = random.Random(7)
    for _ in range(60):
        n = rnd.uniform(200.0, 1500.0)
        lei = mg.LeiSecao2D(s, n, fluencia_ef=rnd.choice((0.0, 1.5)))
        rn = lei._lei_nucleo()
        mx, my = rnd.uniform(-90, 90), rnd.uniform(-40, 40)
        cod, plano, f = rn.curvatura_fria(mx, my)
        ref = lei._curvatura(mx, my, None)
        if cod == 0:
            continue
        if cod == 1:
            assert ref is None
            continue
        assert ref is not None
        assert (ref[2].e0, ref[2].phi_x, ref[2].phi_y) == tuple(plano)
        assert np.array_equal(np.asarray(f).view(np.uint64), ref[1].ravel().view(np.uint64))


def test_lacos_do_numpy_da_barra_conferidos():
    mm, solve, det, _ddot = nucleo.lacos_barra()
    rng = np.random.default_rng(3)
    a = rng.standard_normal((62, 62))
    x = rng.standard_normal(62)
    m = nucleo.modulo()
    assert np.array_equal(np.array(m.matvec_numpy(mm, a.ravel().tolist(), 62, 62, x.tolist())), a @ x)
    assert m.det_numpy(det, a.ravel().tolist(), 62) == np.linalg.det(a)
    assert np.array_equal(np.array(m.solve_numpy(solve, a.ravel().tolist(), x.tolist(), 62)), np.linalg.solve(a, x))
