"""PG.78: a leitura dos momentos da laje (`esforcos._ler_no_nucleo`) e o menor espaçamento livre das barras do pilar
(`verificacao._menor_livre`) no núcleo compilado são, bit a bit, os da referência em Python, que continua nos módulos."""
import os
import random
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.geometria import nucleo
from estructo.lajes import esforcos as es
from estructo.lajes.painel import Painel
from estructo.pilares import verificacao as vf

if nucleo.modulo() is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
precisa = pytest.mark.skipif(es._PICOS_RS is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _caso(rnd):
    """Painel, combinações, barras e momentos ao acaso, com valores repetidos (empates), zeros e linhas de várias barras."""
    x0, y0 = rnd.choice((0.0, -3.25, rnd.uniform(-20, 20))), rnd.uniform(-20, 20)
    lx, ly = rnd.uniform(1.5, 9), rnd.uniform(1.5, 9)
    apoios = {lado: SimpleNamespace(b=rnd.choice((0.12, 0.2, 0.4, 1.0))) for lado in es._LADOS}
    painel = Painel("L1", "L1", x0, y0, x0 + lx, y0 + ly, 0.12, apoios)
    malha = rnd.choice((0.25, 0.35, 0.5))
    elu = [SimpleNamespace(nome=f"C{k}") for k in range(rnd.randint(1, 6))]
    com_torcao, itens, valores = rnd.random() < 0.5, [], [[] for _ in elu]

    def momento():
        return rnd.choice((0.0, -0.0, 1.5, -1.5, rnd.uniform(-8, 8), rnd.uniform(-30, 10)))
    for d in rnd.choice((("x", "y"), ("x",), ("y",))):
        a0, comp, t0, larg = (x0, lx, y0, ly) if d == "x" else (y0, ly, x0, lx)
        for linha in range(rnd.randint(1, 5)):
            transversal = round(t0 + larg * linha / 5, 4)
            nos = [a0 + comp * k / 6 for k in range(7)]
            for a, b in zip(nos, nos[1:]):
                if rnd.random() < 0.2:
                    continue
                cs = [a + (b - a) * k / 3 for k in range(rnd.choice((1, 2, 4)))]
                largura = rnd.choice((0.25, 0.5, rnd.uniform(0.05, 0.6)))
                base = rnd.choice((largura, 0.25))
                pontos = [(c, transversal, 0.0) if d == "x" else (transversal, c, 0.0) for c in cs]
                mxy = [[abs(momento()) / 4 for _ in cs] for _ in elu] if com_torcao else None
                itens.append((f"b{len(itens)}", d, transversal, largura, base, rnd.choice((base, largura)), pontos, mxy))
                for v in valores:
                    v.extend(momento() for _ in cs)
    return painel, malha, elu, itens, valores


def _ler(ler, painel, malha, elu, itens, mys):
    res = es.MomentosLaje(positivo={"x": 0.0, "y": 0.0}, negativo={lado: 0.0 for lado in es._LADOS})
    dicionarios = [{}, {}, {}, {}]
    assert ler(res, painel, malha, elu, itens, mys, *dicionarios) is not False
    # os dicionários das linhas são lidos por chave ou ordenados no `momentos`: a ordem deles não conta; a do `res`, sim
    return repr(res), [sorted((repr(c), repr(v)) for c, v in d.items()) for d in dicionarios]


@precisa
def test_leitura_da_laje_igual_a_referencia():
    rnd = random.Random(78)
    feitos = 0
    for _ in range(400):
        caso = _caso(rnd)
        if caso[3]:
            assert _ler(es._ler_no_nucleo, *caso) == _ler(es._ler_em_python, *caso)
            feitos += 1
    assert feitos > 300


@precisa
@pytest.mark.parametrize("ruim", (np.float64(1.0), 1, float("nan"), float("inf")))
def test_o_que_nao_e_float_fica_na_referencia(ruim):
    painel, malha, elu, itens, mys = _caso(random.Random(5))
    res = es.MomentosLaje()
    mys[0][3] = ruim
    assert es._ler_no_nucleo(res, painel, malha, elu, itens, mys, {}, {}, {}, {}) is False
    assert res == es.MomentosLaje()


@precisa
def test_apoio_sem_um_lado_fica_na_referencia():
    painel, malha, elu, itens, mys = _caso(random.Random(5))
    del painel.apoios["y1"]
    assert es._ler_no_nucleo(es.MomentosLaje(), painel, malha, elu, itens, mys, {}, {}, {}, {}) is False


@precisa
def test_menor_livre_igual_a_referencia(monkeypatch):
    rnd = random.Random(781)
    casos = []
    for _ in range(1500):
        passo = rnd.choice((0.05, 0.1, None))              # malha: muitos pares com a mesma distância
        casos.append([SimpleNamespace(x=rnd.uniform(-1, 1) if passo is None else passo * rnd.randint(-6, 6),
                                      y=rnd.uniform(-1, 1) if passo is None else passo * rnd.randint(-6, 6),
                                      bitola_mm=rnd.choice((10.0, 12.5, 16.0, 25.0)))
                      for _ in range(rnd.choice((0, 1, 2, 4, 12, 40)))])
    casos += [[SimpleNamespace(x=np.float64(b.x), y=b.y, bitola_mm=b.bitola_mm) for b in casos[k]] for k in range(20)]

    def rodar():
        r = []
        for barras in casos:
            v, par = vf._menor_livre(barras)
            r.append((float(v).hex(), None if par is None else [next(i for i, b in enumerate(barras) if b is q) for q in par]))
        return r
    nucleo_ = rodar()
    monkeypatch.setattr(vf, "_MENOR_LIVRE_RS", None)
    assert nucleo_ == rodar()
