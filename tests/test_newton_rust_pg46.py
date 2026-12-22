"""PG.46: o Newton do equilíbrio inteiro no núcleo compilado (solve e ddot do próprio numpy) dá, bit a bit, o mesmo
plano, as mesmas iterações, a mesma norma e a mesma tangente que o Newton em Python; e o `equilibrio` completo
(continuação em carga, região de confiança) sai igual com e sem ele."""
from __future__ import annotations

import os
import random

import numpy as np
import pytest

from estructo.concreto.secao import equilibrio as eq
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.geometria import nucleo

pytestmark = pytest.mark.skipif(
    nucleo.lacos_linalg() is None and not os.environ.get("ESTRUCTO_EXIGIR_NUCLEO"),
    reason="núcleo compilado ausente (o Newton fica no Python)")


def _bits(r):
    x, ok, n, norma, *K = r
    return (x.tobytes(), ok, n, type(norma), np.float64(norma).tobytes()) + tuple(k.tobytes() for k in K)


def _secoes():
    barras = [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.0, 0.21)]
    yield SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, barras)
    yield SecaoConcreto.retangular(Concreto(40.0), 0.3, 0.3, [Barra(x, y, 20.0) for x in (-0.11, 0.11)
                                                                for y in (-0.11, 0.0, 0.11)])
    yield SecaoConcreto.retangular(Concreto(25.0), 0.14, 0.9, [Barra(x, y, 12.5) for x in (-0.04, 0.04)
                                                                for y in np.linspace(-0.4, 0.4, 9)])


def test_ponte_confere_o_numpy():
    assert nucleo.lacos_linalg() is not None


def test_newton_igual_ao_python(monkeypatch):
    rnd = random.Random(46)
    for s in _secoes():
        fn, fm = eq._escala(s)
        w = np.array([1.0 / fn, 1.0 / fm, 1.0 / fm])
        k_reg = 1e-9 * eq._rigidez_inicial(s)
        for _ in range(200):
            alvo = np.array([rnd.uniform(-300, 3000), rnd.uniform(-150, 150), rnd.uniform(-60, 60)])
            x0 = np.array([1e-4, 0.0, 0.0]) if rnd.random() < 0.3 else np.array(
                [rnd.uniform(-1e-3, 2e-3), rnd.uniform(-0.01, 0.01), rnd.uniform(-0.01, 0.01)])
            tol, mi = (1e-11, 40) if rnd.random() < 0.8 else (1e-14, 3)
            novo = eq._newton(s, alvo, x0.copy(), w, k_reg, tol, mi, tangente=True)
            with monkeypatch.context() as m:
                m.setattr(eq, "lacos_linalg", lambda: None)
                ref = eq._newton(s, alvo, x0.copy(), w, k_reg, tol, mi, tangente=True)
            assert _bits(novo) == _bits(ref)


def test_equilibrio_igual_ao_python(monkeypatch):
    rnd = random.Random(4646)
    for s in _secoes():
        for _ in range(60):
            n, mx, my = rnd.uniform(-500, 4000), rnd.uniform(-250, 250), rnd.uniform(-90, 90)
            novo = eq.equilibrio(s, n, mx, my)
            with monkeypatch.context() as m:
                m.setattr(eq, "lacos_linalg", lambda: None)
                ref = eq.equilibrio(s, n, mx, my)
            assert repr(novo) == repr(ref)
