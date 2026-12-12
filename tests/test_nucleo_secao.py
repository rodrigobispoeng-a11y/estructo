"""PG.R2 (ADR-0017): `integracao.esforcos` no núcleo compilado (`estructo_nucleo.SecaoNucleo`) dá, bit a bit e com o
mesmo tipo, a resposta da conta em Python (que continua no código e é a reserva).

Oráculo: a própria `esforcos` em Python (a seção sem o núcleo). Casos sorteados com semente fixa: seções retangular,
circular, em L e vazada, barras de dois aços, com e sem o desconto do concreto, diagramas do ELU e da 2ª ordem (com
fluência), planos de todas as direções, inclusive os que deixam a seção inteira comprimida, tracionada ou na quebra,
e lados paralelos à linha neutra. Também a soma (`ndarray.sum`) e o laço de potência do numpy.

Sem a biblioteca compilada os testes são pulados, salvo com ESTRUCTO_EXIGIR_NUCLEO=1 (job «núcleo Rust» do CI)."""
from __future__ import annotations

import os
import random
from dataclasses import replace

import numpy as np
import pytest

from estructo.concreto.secao import integracao as it
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao
from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM, Aco, Concreto
from estructo.geometria import nucleo

rs = nucleo.modulo()
if rs is None and os.environ.get("ESTRUCTO_EXIGIR_NUCLEO") == "1":
    raise RuntimeError("ESTRUCTO_EXIGIR_NUCLEO=1 e a biblioteca estructo_nucleo não foi encontrada")
_precisa = pytest.mark.skipif(rs is None, reason="estructo_nucleo (Rust) não compilado neste ambiente")


def _bits(e):
    return (type(e.n), type(e.mx), type(e.my), e.tangente.dtype, e.tangente.shape,
            np.float64(e.n).tobytes(), np.float64(e.mx).tobytes(), np.float64(e.my).tobytes(), e.tangente.tobytes())


def _python(secao, plano):
    geo = it._geometria(secao)
    guardado = geo[4].get("nucleo", ...)
    geo[4]["nucleo"] = None
    try:
        return it.esforcos(secao, plano)
    finally:
        geo[4]["nucleo"] = guardado


def _secoes():
    c25 = Concreto(25.0)
    c40 = Concreto(40.0, diagrama=DIAGRAMA_SEGUNDA_ORDEM, fluencia=0.7)
    ca50, ca60 = Aco(), Aco(fyk=600.0)
    def barras(b, h, aco2=ca60):
        d = 0.04
        return [Barra(-b / 2 + d, -h / 2 + d, 16.0), Barra(b / 2 - d, -h / 2 + d, 16.0),
                Barra(b / 2 - d, h / 2 - d, 20.0, aco2), Barra(-b / 2 + d, h / 2 - d, 20.0, aco2),
                Barra(0.0, h / 2 - d, 12.5), Barra(0.0, -h / 2 + d, 12.5, aco2)]
    yield SecaoConcreto.retangular(c25, 0.2, 0.5, barras(0.2, 0.5))
    yield SecaoConcreto.retangular(c40, 0.3, 0.3, barras(0.3, 0.3, ca50), descontar_concreto_nas_barras=False)
    yield SecaoConcreto.circular(c25, 0.4, [Barra(0.15 * np.cos(a), 0.15 * np.sin(a), 16.0)
                                            for a in np.linspace(0, 2 * np.pi, 9)[:-1]], lados=48)
    l_ = np.array([[0, 0], [0.6, 0], [0.6, 0.15], [0.15, 0.15], [0.15, 0.8], [0, 0.8]], float) - [0.2, 0.3]
    yield SecaoConcreto(c40, [l_], [], [Barra(-0.16, -0.26, 16.0), Barra(0.56, -0.26, 16.0), Barra(-0.16, 0.46, 16.0)])
    ext = np.array([[-0.4, -0.4], [0.4, -0.4], [0.4, 0.4], [-0.4, 0.4]], float)
    furo = np.array([[-0.2, -0.2], [-0.2, 0.2], [0.2, 0.2], [0.2, -0.2]], float)
    yield SecaoConcreto(c25, [ext], [furo], barras(0.8, 0.8))


def _planos(secao, rng):
    ec2 = secao.concreto.eps_c2
    for _ in range(150):
        k = rng.uniform(-0.05, 0.05)
        th = rng.uniform(0, 2 * np.pi)
        yield PlanoDeformacao(rng.uniform(-0.004, 0.004), k * np.sin(th), k * np.cos(th))
    for th in np.linspace(0, 2 * np.pi, 17):        # inclusive linhas neutras paralelas aos lados
        yield PlanoDeformacao(0.001, 0.01 * np.sin(th), 0.01 * np.cos(th))
    yield PlanoDeformacao(ec2, 1e-3, 0.0)
    yield PlanoDeformacao(0.0, 0.0, 0.02)
    yield PlanoDeformacao(0.01, 0.001, -0.0)                # toda comprimida
    yield PlanoDeformacao(-0.01, -0.0, 0.002)               # toda tracionada
    yield PlanoDeformacao(1e-4, 0.0, 0.0)                    # uniforme: fica no Python
    x = np.array([2e-4, 3e-3, -1e-3])                       # numpy.float64, como no Newton
    yield PlanoDeformacao(*x)


@_precisa
def test_lacos_do_numpy_conferidos():
    assert nucleo.lacos_numpy() is not None


@_precisa
def test_soma_igual_ao_numpy():
    r = np.random.default_rng(7)
    for n in list(range(0, 300)) + [511, 1000, 4097, 9000]:
        x = r.standard_normal(n) * 10.0 ** r.uniform(-8, 8, n)
        assert np.float64(rs.soma_como_numpy(x.tolist())).tobytes() == np.float64(x.sum()).tobytes()


@_precisa
def test_esforcos_iguais_bit_a_bit():
    rng = random.Random(20261211)
    total = 0
    for secao in _secoes():
        assert it._secao_nucleo(secao, it._geometria(secao)) is not None
        for plano in _planos(secao, rng):
            assert _bits(it.esforcos(secao, plano)) == _bits(_python(secao, plano)), plano
            total += 1
    assert total > 800


@_precisa
def test_fora_do_nucleo_fica_no_python():
    sec = SecaoConcreto.retangular(Concreto(70.0), 0.3, 0.3, [Barra(0.1, 0.1, 16.0)])   # n ≠ 2
    assert it._secao_nucleo(sec, it._geometria(sec)) is None
    sec2 = replace(sec, concreto=Concreto(30.0))
    assert it._secao_nucleo(sec2, it._geometria(sec2)) is not None


def _sem_nucleo(secao, f):
    geo = it._geometria(secao)
    guardado = geo[4].get("nucleo", ...)
    geo[4]["nucleo"] = None
    try:
        return f()
    finally:
        geo[4]["nucleo"] = guardado


def _fbits(t):
    return tuple((type(v), np.float64(v).tobytes()) for v in t)


@_precisa
def test_resultantes_iguais_bit_a_bit():
    """PG.R3: `resultantes` (plano a plano) e `resultantes_varios` (as amostras de uma direção do ELU) no núcleo."""
    rng = random.Random(7)
    total = 0
    for secao in _secoes():
        planos = list(_planos(secao, rng))
        for plano in planos:
            assert _fbits(it.resultantes(secao, plano)) == _fbits(_sem_nucleo(secao, lambda: it.resultantes(secao, plano)))
            total += 1
        for k in range(0, len(planos), 7):      # lotes de vários tamanhos, com planos uniformes e paralelos no meio
            lote = planos[k:k + 1 + k % 9]
            a = it.resultantes_varios(secao, lote)
            b = _sem_nucleo(secao, lambda: it.resultantes_varios(secao, lote))
            assert [_fbits(x) for x in a] == [_fbits(x) for x in b]
            total += len(lote)
    assert total > 1000
