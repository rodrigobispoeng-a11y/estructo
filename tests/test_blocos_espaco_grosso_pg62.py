"""PG.62: o espaço grosso do sólido do bloco pela fatoração esparsa. Oráculo: a decomposição em autovalores de antes
(`_de_antes`) e a solução direta do sistema (LU)."""
from __future__ import annotations

import pickle

import numpy as np
import pytest
from scipy.sparse.linalg import spsolve

from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo


@pytest.fixture(scope="module")
def sistema():
    est = tuple(Estaca(f"E{i}", a, b, 0.30, rigidez_axial=2e5)
                for i, (a, b) in enumerate([(-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)], 1))
    b = Bloco("BP", ((-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)), 0.50, est,
              (PilarNoBloco("P1", 0.1, 0.0, retangulo(0.30, 0.30)),), fck=30.0)
    return so.preparar(b, 0.15)


def _de_antes(K, Z):
    E = (Z.T @ K @ Z).toarray()
    w, V = np.linalg.eigh(E)
    ok = w > w.max() * 1e-12
    return Z, (V[:, ok] / w[ok]) @ V[:, ok].T


def test_inversa_esparsa_igual_a_dos_autovalores(sistema):
    Z = so.base_grossa(sistema)
    R = np.random.default_rng(1).normal(size=(Z.shape[1], 3))
    _, inv = so.espaco_grosso(sistema.Kr, Z)
    assert isinstance(inv, so._InversaEsparsa)
    certo = _de_antes(sistema.Kr, Z)[1] @ R
    assert np.abs(inv @ R - certo).max() < 1e-9 * np.abs(certo).max()
    assert np.array_equal(pickle.loads(pickle.dumps(inv)) @ R, inv @ R)          # viaja entre processos


def test_unitarios_iguais_aos_da_solucao_direta(sistema):
    comps = [("P1", k) for k in range(6)]
    U, chaves = so.unitarios(sistema, comps, True)
    sistema_antes = so.Sistema(**{**vars(sistema), "_grosso": _de_antes(sistema.Kr, so.base_grossa(sistema))})
    A, _ = so.unitarios(sistema_antes, comps, True)
    assert (np.abs(U - A).max(axis=0) <= 1e-9 * np.abs(A).max(axis=0)).all()
    j = chaves.index(("P1", 2))
    F = np.zeros(sistema.Kr.shape[0])
    F[sistema.coluna_pilar("P1", 2)] = -1.0
    direto = spsolve(sistema.Kr.tocsc(), F)
    assert np.abs(U[:, j] - direto).max() < 1e-8 * np.abs(direto).max()


def test_modo_sem_rigidez_fica_com_a_pseudo_inversa(sistema):
    Z = so.base_grossa(sistema).tolil()
    Z[:, 4] = Z[:, 3]                                                   # dois modos iguais: E singular
    Z = Z.tocsr()
    _, inv = so.espaco_grosso(sistema.Kr, Z)
    assert isinstance(inv, np.ndarray)
    assert np.array_equal(inv, _de_antes(sistema.Kr, Z)[1])                       # a mesma conta de antes
