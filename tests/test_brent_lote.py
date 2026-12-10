"""M5c (revisão do código, 10/12/2026): Brent em passo travado para as 25 direções da varredura do ELU.

Oráculos independentes: (1) `scipy.optimize.brentq`, a implementação de referência que o código porta linha a linha:
mesma raiz BIT A BIT em funções lisas, com quebras e com degraus, e o mesmo erro quando os sinais não trocam;
(2) as próprias equações: no t achado pela varredura em lote, N do plano de ruína integrado por fora
(`integracao.resultantes`) é o N pedido; (3) a busca de t de antes, uma direção por vez com o brentq do SciPy, dá o
mesmo t, bit a bit.
"""
import math
import random
from functools import partial

import numpy as np
import pytest
from scipy.optimize import brentq

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto, elu
from estructo.concreto.secao.brent_lote import Brent, brent
from estructo.concreto.secao.integracao import memoria, resultantes

FUNCOES = [
    lambda x, c: x ** 3 - c,
    lambda x, c: math.tanh(5 * (x - c)) + 0.01 * x,
    lambda x, c: (x - c) if x < c else 3 * (x - c) ** 2 + 0.1 * (x - c),     # quebra na derivada, como N(t)
    lambda x, c: math.exp(x) - 1 - c,
    lambda x, c: math.floor(10 * (x - c)) + 0.5,                                # degraus
]


def _erro(fun):
    try:
        return fun()
    except ValueError:
        return ValueError


def test_mesma_raiz_que_o_brentq_do_scipy_bit_a_bit():
    rnd = random.Random(1)
    for _ in range(5000):
        f0, c = rnd.choice(FUNCOES), rnd.uniform(0.1, 2.9)
        a, b = rnd.uniform(0.0, c), rnd.uniform(c, 3.0)
        if rnd.random() < 0.5:
            a, b = b, a
        xtol = rnd.choice([1e-12, 1e-6, 1e-3])
        g = partial(f0, c=c)
        esperado = _erro(partial(brentq, g, a, b, xtol=xtol))
        achado = _erro(partial(brent, g, a, b, xtol=xtol))
        assert achado == esperado


def test_sinais_iguais_e_nan_recusados_como_no_scipy():
    with pytest.raises(ValueError):
        Brent(0.0, 1.0, 1.0, 2.0, 1e-12)
    with pytest.raises(ValueError):
        Brent(0.0, 1.0, -1.0, float("nan"), 1e-12)
    assert Brent(0.0, 1.0, 0.0, 2.0, 1e-12).raiz == 0.0
    assert Brent(0.0, 1.0, -1.0, 0.0, 1e-12).raiz == 1.0


def test_passo_travado_igual_a_cada_busca_sozinha():
    rnd = random.Random(2)
    casos = [(rnd.choice(FUNCOES), rnd.uniform(0.2, 2.8)) for _ in range(40)]
    buscas = [Brent(0.0, 3.0, f(0.0, c), f(3.0, c), 1e-12) for f, c in casos]
    ativas = list(range(len(casos)))
    while ativas:
        pedidos = [(k, buscas[k].proximo()) for k in ativas]
        pedidos = [(k, x) for k, x in pedidos if x is not None]
        for k, x in pedidos:
            f, c = casos[k]
            buscas[k].receber(f(x, c))
        ativas = [k for k, _ in pedidos]
    for (f, c), busca in zip(casos, buscas):
        assert busca.raiz == brentq(partial(f, c=c), 0.0, 3.0, xtol=1e-12)


def _retangulo(b, h, phi, nx, ny, c=0.04):
    xs = [-b / 2 + c + i * (b - 2 * c) / (nx - 1) for i in range(nx)]
    ys = [-h / 2 + c + j * (h - 2 * c) / (ny - 1) for j in range(ny)]
    barras = [Barra(x, y, phi) for x in xs for y in ys if x in (xs[0], xs[-1]) or y in (ys[0], ys[-1])]
    return SecaoConcreto.retangular(Concreto(30.0), b, h, barras)


SECOES = [_retangulo(0.20, 0.50, 12.5, 2, 4), _retangulo(0.40, 0.40, 20.0, 3, 3), _retangulo(0.20, 1.20, 10.0, 2, 8),
          SecaoConcreto(Concreto(25.0), [[(-0.2, -0.2), (0.4, -0.2), (0.4, 0.0), (0.0, 0.0), (0.0, 0.4), (-0.2, 0.4)]],
                        [], [Barra(-0.16, -0.16, 16.0), Barra(0.36, -0.16, 16.0), Barra(0.36, -0.04, 16.0),
                             Barra(-0.16, 0.36, 16.0), Barra(-0.04, 0.36, 16.0), Barra(-0.04, -0.04, 16.0)]),
          SecaoConcreto.circular(Concreto(30.0), 0.40, [Barra(0.15 * math.cos(a), 0.15 * math.sin(a), 16.0)
                                                         for a in np.linspace(0.0, 2.0 * math.pi, 8, endpoint=False)],
                                 lados=32)]


def _t_antes(secao, theta, n_alvo, amostras=13):
    """A busca de t de antes do M5c, uma direção por vez com o brentq do SciPy (oráculo)."""
    ts = np.linspace(0.0, 3.0, amostras)
    ns = [resultantes(secao, elu.plano_de_ruina(secao, theta, float(t)))[0] - n_alvo for t in ts]
    if abs(ns[-1]) < 1e-9:
        return 3.0
    for k in range(amostras - 1, 0, -1):
        if ns[k - 1] * ns[k] <= 0.0:
            if ns[k - 1] == 0.0:
                return float(ts[k - 1])
            return brentq(lambda t: resultantes(secao, elu.plano_de_ruina(secao, theta, t))[0] - n_alvo,
                          ts[k - 1], ts[k], xtol=1e-12)
    return None


@pytest.mark.parametrize("k", range(len(SECOES)))
def test_varredura_em_lote_igual_a_busca_de_antes(k):
    secao = SECOES[k]
    lo, hi = elu.limites_normal(secao)
    rnd = random.Random(k)
    thetas = [float(th) for th in np.linspace(0.0, 2.0 * math.pi, 25)]
    for n in [lo + (hi - lo) * rnd.uniform(0.02, 0.98) for _ in range(4)] + [hi + 1.0]:
        memoria(secao).clear()
        elu._ts_para_normal(secao, thetas, n)
        for th in thetas:
            t = elu._t_para_normal(secao, th, n)
            assert t == _t_antes(secao, th, n)
            if t is not None:
                r = resultantes(secao, elu.plano_de_ruina(secao, th, t))
                assert r[0] == pytest.approx(n, rel=1e-9, abs=1e-6)
