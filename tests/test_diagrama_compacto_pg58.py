"""PG.58 (23/12/2026): os diagramas das vigas em matriz enquanto ninguém os lê. Oráculo: o mesmo diagrama em tuplas."""
import copy
import pickle
from dataclasses import replace

import numpy as np

from estructo.vigas.esforcos import ELU, DiagramaViga

X, M, V = (0.0, 1.5, 1.5, 4.0), (0.0, -0.0, 5e-324, 1 / 3), (1.0, -2.0, 3.0, 0.1)


def _par(*series):
    a, b = DiagramaViga("c1", ELU, *series), DiagramaViga("c1", ELU, *series)
    b.compactar()
    assert "x" not in b.__dict__
    return a, b


def test_leitura_igual_e_volta_as_tuplas():
    for series in ((X, M, V, V), (X, M), (X, M, (), V)):
        for ler in (repr, hash, lambda d: (d.x, d.m, d.v, d.t), lambda d: d.valor("v", 1.5, "dir"),
                    lambda d: d.valor("t", 2.0), lambda d: repr(replace(d, nome="c2")), lambda d: repr(copy.copy(d)),
                    lambda d: repr(pickle.loads(pickle.dumps(d)))):
            a, b = _par(*series)
            assert ler(b) == ler(a)
        a, b = _par(*series)
        assert a == b and type(b.x) is tuple and type(b.m[0]) is float
        assert b.__dict__ == a.__dict__


def test_fica_como_esta_o_que_nao_e_float_ou_tem_outro_tamanho():
    for series in ((X, tuple(np.array(M)), V), (X, (0, 1, 2, 3)), (X, M[:2]), ((), ())):
        d = DiagramaViga("c1", ELU, *series)
        d.compactar()
        assert "x" in d.__dict__ and d.m is series[1]


def test_vazio_e_duas_vezes():
    a, b = _par(X, M, V)
    b.compactar()
    assert b == a
    assert not hasattr(a, "outro")
