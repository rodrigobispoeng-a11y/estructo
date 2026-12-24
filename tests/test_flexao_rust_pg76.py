"""PG.76: a linha neutra de `flexao.verificar` no núcleo compilado é, bit a bit, a da bissecção em Python (a referência,
que continua no módulo). Seções retangulares e T, momento positivo e negativo, C20 a C90, até 8 camadas."""
import dataclasses
import math
import os
import random

import numpy as np
import pytest

from estructo.geometria import nucleo
from estructo.vigas import flexao as fx

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(fx._LINHA_NEUTRA_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _rodar(args):
    try:
        return repr(dataclasses.asdict(fx.verificar(*args)))      # repr do float é exato (vai e volta)
    except fx.ErroEntrada as erro:
        return f"erro: {erro}"


@precisa
def test_verificar_igual_a_referencia(monkeypatch):
    rnd = random.Random(20261224)
    casos = []
    for _ in range(4000):
        bw, h = rnd.uniform(12, 60), rnd.uniform(20, 150)
        t = rnd.random() < 0.5
        sec = fx.secao(bw, h, bw * rnd.uniform(1, 6) if t else None, h * rnd.uniform(0.05, 0.4) if t else None)
        camadas = [fx.Camada(rnd.uniform(0.3, 12) * rnd.choice((1, 1, 1, 6)), h * rnd.uniform(0.75, 0.96))
                   for _ in range(rnd.randint(1, 4))]
        camadas += [fx.Camada(rnd.uniform(0.0, 8), h * rnd.uniform(0.02, 0.5)) for _ in range(rnd.randint(0, 4))]
        casos.append((sec, camadas, fx.concreto(rnd.choice((20.0, 25.0, 30.0, 40.0, 50.0, 70.0, 90.0))),
                      fx.aco(rnd.choice((250.0, 500.0, 600.0))), rnd.random() < 0.5))
    nucleo_ = [_rodar(c) for c in casos]
    monkeypatch.setattr(fx, "_LINHA_NEUTRA_RS", None)
    assert nucleo_ == [_rodar(c) for c in casos]
    assert not any(r.startswith("erro") for r in nucleo_)


@precisa
def test_o_que_nao_e_float_fica_na_referencia():
    dados = [46.0, 3.5e-3, fx.EPS_SU, 0.8, 1.5, 50.0, 20.0, 0.0, 20.0, 43.5, 21000.0]
    x = fx._LINHA_NEUTRA_RS(dados, [5.0], [46.0])
    assert x == pytest.approx(5.0 * 43.5 / (1.5 * 20.0 * 0.8), rel=1e-12)       # As·fyd = σcd·b·λ·x
    for areas, ys in (([np.float64(5.0)], [46.0]), ([5], [46.0]), ([5.0], [math.nan])):
        assert fx._LINHA_NEUTRA_RS(dados, areas, ys) is None
