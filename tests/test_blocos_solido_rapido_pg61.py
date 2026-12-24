"""PG.61: o sólido do bloco montado e resolvido mais rápido, com os mesmos números bit a bit, e os blocos em processos.

Oráculos: a montagem de antes (`K = K + lote`, copiada aqui), o produto `K @ P` do scipy e o processamento em série."""
from __future__ import annotations

import math
import pickle
from dataclasses import replace

import numpy as np
import pytest
from scipy import sparse

from estructo import processos_trabalho as pt
from estructo.fundacoes.blocos import bielas as bi
from estructo.fundacoes.blocos import processamento as pb
from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.cargas import ELU, FREQUENTE, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros


def _bloco(h=0.50, x=0.1) -> Bloco:
    est = tuple(Estaca(f"E{i}", a, b, 0.30, rigidez_axial=2e5)
                for i, (a, b) in enumerate([(-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)], 1))
    cont = ((-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9))
    return Bloco("BP", cont, h, est, (PilarNoBloco("P1", x, 0.0, retangulo(0.30, 0.30)),), fck=30.0)


def _rigidez_de_antes(m, E, nu):
    n = 3 * len(m.nos)
    grupos: dict = {}
    for e in range(len(m.elementos)):
        grupos.setdefault(tuple(round(v, 9) for v in m.tamanho(e)), []).append(e)
    K = sparse.csr_matrix((n, n))
    for (dx, dy, dz), es in grupos.items():
        ke = so.rigidez_caixa(dx, dy, dz, E, nu)
        for c in range(0, len(es), 400):
            lote = m.elementos[es[c:c + 400]]
            gl = (3 * lote[:, :, None] + np.arange(3)).reshape(len(lote), 60)
            lin, col = np.repeat(gl, 60, axis=1).ravel(), np.tile(gl, (1, 60)).ravel()
            K = K + sparse.csr_matrix((np.tile(ke.ravel(), len(lote)), (lin, col)), shape=(n, n))
    return K


def _iguais(a, b):
    assert a.shape == b.shape
    assert np.array_equal(a.indptr, b.indptr) and np.array_equal(a.indices, b.indices)
    assert a.data.tobytes() == b.data.tobytes()


@pytest.mark.parametrize("faixa", [40000, 700])                     # numa faixa de linhas só e em várias
def test_montagem_igual_a_soma_lote_a_lote(monkeypatch, faixa):
    monkeypatch.setattr(so, "LINHAS_POR_FAIXA", faixa)
    m = so.montar(_bloco(), 0.12)
    _iguais(so.rigidez_global(m, 2.7e7, 0.2), _rigidez_de_antes(m, 2.7e7, 0.2))


def test_soma_na_diagonal_igual_a_das_listas():
    K = sparse.random(40, 40, 0.2, format="csr", random_state=3)      # várias posições da diagonal não existem
    somas = [(3, 0.1), (3, 0.2), (17, 1e9), (25, -0.7)]
    L = K.tolil()
    for g, v in somas:
        L[g, g] += v
    _iguais(so._somar_na_diagonal(K.copy(), somas), L.tocsr())


def test_produto_em_fios_igual_ao_do_scipy(monkeypatch):
    monkeypatch.setattr(so, "TERMOS_EM_FIOS", 1)
    K = so.preparar(_bloco(), 0.15).Kr
    P = np.random.default_rng(7).normal(size=(K.shape[0], 5))
    with so._Produto(K, 5) as produto:
        assert produto(P).tobytes() == (K @ P).tobytes()
        assert produto(P[:, ::-1]).tobytes() == (K @ P[:, ::-1]).tobytes()       # sem ser contínua na memória


def _tarefas():
    crit = parametros()
    saida = []
    for k, (h, x) in enumerate([(0.50, 0.1), (0.90, 0.0), (0.80, 0.05)]):
        combs = [Combinacao("ELU 1", ELU, (), Carregamento("ELU 1", {"P1": Esforcos(N=900.0 + 50 * k, Mx=20.0)}, True, 1.4),
                            False),
                 Combinacao("FREQ", FREQUENTE, (), Carregamento("FREQ", {"P1": Esforcos(N=500.0, Mx=10.0)}, True, 1.0),
                            False)]
        b = _bloco(h, x)
        item = pb.BlocoProcessado(f"b{k}", f"B{k}", "pav", combs[:1], frequentes=combs[1:])
        saida.append((item, b, b, replace(crit, flexivel="sempre pelo sólido") if k == 0 else crit, None, False, 0.3))
    return saida


def test_blocos_em_processos_iguais_ao_serial():
    serial = pb._calcular_itens(_tarefas(), 1)
    juntos = pb._calcular_itens(_tarefas(), 2)
    assert [i.bloco_id for i in juntos] == ["b0", "b1", "b2"]
    assert any(i.flexivel is not None for i in serial) and any(i.flexivel is None for i in serial)
    for a, b in zip(serial, juntos):
        assert repr(a.resultado) == repr(b.resultado)
        assert repr(a.armacao) == repr(b.armacao) and repr(a.fissuracao) == repr(b.fissuracao)
        assert repr(a.flexivel and a.flexivel.resultados) == repr(b.flexivel and b.flexivel.resultados)
        assert a.erro == b.erro and a.avisos == b.avisos
        assert pickle.loads(pickle.dumps(b)).erro == b.erro


def _braco_de_antes(n_eq, a, b, c, lado_x, lado_y, braco, lim, x_max):
    x = 0.0
    while x < x_max:
        z = braco(x)
        sen2 = math.sin(math.atan2(z, c)) ** 2 if c > 1e-9 else 1.0
        if n_eq / (min(a + 2 * x, lado_x) * min(b + 2 * x, lado_y) * sen2) <= lim:
            break
        x += bi.PASSO_X_TQS
    return x


@pytest.mark.parametrize("n_eq", [100.0, 9000.0, 20000.0, 28000.0, 1e6])          # cabe em x = 0, no meio e nunca
@pytest.mark.parametrize("c, lado", [(0.0, math.inf), (0.9, math.inf), (0.9, 0.8)])
def test_braco_do_tqs_igual_ao_laco(n_eq, c, lado):
    args = (n_eq, 0.40, 0.60, c, lado, lado, lambda x: 0.9 * (1.4 - 0.05 - x / 2), 0.85 * 0.84 * 40e3 / 1.4, 0.7)
    assert bi._primeiro_x(*args) == _braco_de_antes(*args)


def test_um_fio_de_algebra_volta_ao_que_estava():
    controles = pt._controles_do_openblas()
    antes = [ler() for ler, _ in controles]
    with pt.um_fio_de_algebra():
        assert all(ler() == 1 for ler, _ in controles)
    assert [ler() for ler, _ in controles] == antes
