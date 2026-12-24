"""G1c: a verificação ELU da seção no núcleo (`EluNucleo`: limites de N, varredura da curva Mx-My com a busca de t
pela porta do brentq, direção do momento pelo Newton e o aproveitamento) dá, bit a bit, os mesmos aproveitamentos que
`elu.aproveitamentos_em_ordem` em Python, em seções simétricas e assimétricas, com N dentro e fora dos limites."""
from __future__ import annotations

import math
import os
import random

import numpy as np
import pytest

from estructo.concreto.secao import elu
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.geometria import nucleo

pytestmark = pytest.mark.skipif(
    not hasattr(nucleo.modulo(), "EluNucleo") and not os.environ.get("ESTRUCTO_EXIGIR_NUCLEO"),
    reason="núcleo compilado ausente (o ELU fica no Python)")


def _secoes():
    return [
        SecaoConcreto.retangular(Concreto(30.0), 0.2, 0.5, [Barra(x, y, 16.0) for x in (-0.06, 0.06)
                                                            for y in (-0.21, 0.0, 0.21)]),
        SecaoConcreto.retangular(Concreto(40.0), 0.25, 0.25, [Barra(x, y, 12.5) for x in (-0.09, 0.09)
                                                              for y in (-0.09, 0.09)]),
        SecaoConcreto.retangular(Concreto(25.0), 0.19, 0.6, [Barra(-0.055, y, 10.0) for y in (-0.25, 0.25)]
                                 + [Barra(0.055, y, 20.0) for y in (-0.25, 0.0, 0.25)]),
        SecaoConcreto.retangular(Concreto(50.0), 0.14, 1.2, [Barra(x, y, 10.0) for x in (-0.035, 0.035)
                                                             for y in np.linspace(-0.55, 0.55, 7)]),
    ]


def _bits(us):
    return [np.float64(u).view(np.uint64) for u in us]


def test_aproveitamentos_iguais_ao_python():
    rnd = random.Random(20261212)
    vistos = set()
    for s in _secoes():
        n_min, n_max = elu.limites_normal(s)
        en = elu._elu_nucleo(s)
        assert en is not None
        for _ in range(12):
            n = rnd.choice((rnd.uniform(n_min, n_max), rnd.uniform(0.05, 0.95) * n_max, n_max * 1.01, n_min * 1.01))
            ms = [(rnd.uniform(-1, 1) * 10 ** rnd.uniform(-1, 2.5), rnd.uniform(-1, 1) * 10 ** rnd.uniform(-1, 2.5))
                  for _ in range(8)] + [(0.0, 0.0), (5.0, 0.0), (0.0, -5.0)]
            ref = list(elu._aproveitamentos_em_ordem_py(s, n, ms))
            # tudo, sem parar (o gerador pede o seguinte mesmo depois de um aproveitamento > 1)
            rust = list(elu._aproveitamentos_no_nucleo(en, s, n, ms))
            assert _bits(rust) == _bits(ref)
            vistos.update("inf" if math.isinf(u) else ("> 1" if u > 1 else "≤ 1") for u in ref)
    assert vistos == {"inf", "> 1", "≤ 1"}


def test_gerador_publico_usa_o_nucleo_e_para_na_falha(monkeypatch):
    s = _secoes()[0]
    chamadas = []
    en = elu._elu_nucleo(s)

    class Espiao:
        def aproveitamentos(self, *a):
            chamadas.append(a[1])
            return en.aproveitamentos(*a)

    monkeypatch.setattr(elu, "_elu_nucleo", lambda secao: Espiao())
    n = 0.4 * elu.limites_normal(s)[1]
    ms = [(1.0, 1.0), (900.0, 50.0), (2.0, 0.5)]
    g = elu.aproveitamentos_em_ordem(s, n, ms)
    assert next(g) <= 1.0 and next(g) > 1.0
    assert len(chamadas) == 1                       # parou no primeiro acima de 1
    assert next(g) <= 1.0                           # e continua quando pedem
    assert len(chamadas) == 2


def test_resto_igual_ao_math_remainder():
    rnd = random.Random(5)
    for _ in range(20000):
        x = rnd.uniform(-20, 20) * 10 ** rnd.randint(-8, 2)
        assert nucleo.modulo().resto_py(x, 2.0 * math.pi) == math.remainder(x, 2.0 * math.pi)
    for x in (math.pi, -math.pi, 3 * math.pi, 0.0, -0.0, 2 * math.pi):
        a, b = nucleo.modulo().resto_py(x, 2.0 * math.pi), math.remainder(x, 2.0 * math.pi)
        assert math.copysign(1, a) == math.copysign(1, b) and a == b


def test_secao_verificada_no_nucleo_sai_da_memoria():
    """PG.59: a seção com o `EluNucleo` guardado é recolhida quando ninguém mais a usa (antes, o ciclo pelo objeto do
    Rust, que o coletor não enxerga, a segurava para sempre)."""
    import gc
    import weakref

    from estructo.concreto.secao import integracao
    s = _secoes()[0]
    assert list(elu.aproveitamentos_em_ordem(s, 400.0, [(5.0, 3.0)])) and elu._elu_nucleo(s) is not None
    vista = weakref.ref(s)
    integracao._POR_CONTEUDO.clear()
    del s
    gc.collect()
    assert vista() is None


def test_razao_ao_contorno_igual_ao_python():
    """PG.70: a verificação das faixas da 15.9.3 (razão do momento ao contorno da curva Mx-My) no núcleo."""
    rnd = random.Random(20261224)
    fora = dentro = 0
    for s in _secoes():
        n_min, n_max = elu.limites_normal(s)
        en = elu._elu_nucleo(s)
        for _ in range(10):
            n = rnd.uniform(0.9 * n_min, 0.95 * n_max)
            for _ in range(8):
                mx, my = (rnd.uniform(-1, 1) * 10 ** rnd.uniform(-1, 2.5) for _ in range(2))
                r = en.razao_ao_contorno(n, mx, my)
                ref = elu._razao_ao_contorno_py(s, n, mx, my)
                assert r is not None and _bits([r]) == _bits([ref]) == _bits([elu._razao_ao_contorno(s, n, mx, my)])
                fora, dentro = fora + (ref > 1.0), dentro + (ref <= 1.0)
    assert fora and dentro
