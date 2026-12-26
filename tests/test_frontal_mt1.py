"""MT.1: Cholesky multifrontal das ligações metálicas. Oráculos: a solução direta densa (LU do LAPACK) e a mesma análise com a fatoração de antes."""
from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp

from estructo.mef import modelo as mo
from estructo.mef import nao_linear as nl
from estructo.mef import plasticidade as pl
from estructo.mef.frontal import Frentes


def _grade(lados: tuple[int, int, int], mudanca: float = 0.0):
    """(K em CSC na ordem da dissecção, começo dos blocos, r): molas entre vizinhos de uma grade irregular, com 6 GL por nó."""
    sorte = np.random.default_rng(7)
    nos = np.array(list(np.ndindex(lados)), float) + 0.1 * sorte.random((int(np.prod(lados)), 3))
    n = len(nos)
    pares = [(i, j) for i in range(n) for j in range(i) if np.linalg.norm(nos[i] - nos[j]) < 1.6]
    viz = sp.coo_matrix((np.ones(2 * len(pares)), np.array([*pares, *((j, i) for i, j in pares)]).T), shape=(n, n)).tocsr()
    blocos = nl._dissecar(nos, viz)
    pos = np.empty(n, int)
    pos[np.concatenate(blocos)] = np.arange(n)
    K = np.zeros((6 * n, 6 * n))
    for i, j in pares:
        a = sorte.random((6, 6))
        k, gi, gj = a @ a.T + np.eye(6), 6 * pos[i] + np.arange(6), 6 * pos[j] + np.arange(6)
        for g, h, s in ((gi, gi, 1), (gj, gj, 1), (gi, gj, -1), (gj, gi, -1)):
            K[np.ix_(g, h)] += s * k
    K += np.eye(6 * n) * (0.5 + mudanca)
    return K, 6 * np.cumsum([0, *map(len, blocos)]), sorte.random(6 * n)


@pytest.mark.parametrize("lados", ((2, 2, 1), (7, 6, 1), (6, 6, 5)))
def test_a_solucao_e_a_da_matriz_cheia(lados):
    K, blocos, r = _grade(lados)
    c = sp.csc_matrix(K)
    frentes = Frentes(c.indices, c.indptr, blocos)
    x = frentes.fatorar(c.data).solve(r)
    assert x == pytest.approx(np.linalg.solve(K, r), rel=1e-9)
    assert frentes.fatorar(2 * c.data).solve(r) == pytest.approx(x / 2, rel=1e-12)          # a parte simbólica serve a outros valores


def test_a_que_nao_e_definida_positiva_nao_se_fatora():
    K, blocos, _r = _grade((6, 5, 1), mudanca=-40.0)
    assert np.linalg.eigvalsh(K)[0] < 0
    c = sp.csc_matrix(K)
    assert Frentes(c.indices, c.indptr, blocos).fatorar(c.data) is None


def test_a_analise_plastica_e_a_mesma(monkeypatch):
    """Chapa em balanço além do escoamento na raiz (M = 1,3 My): o mesmo caminho da carga e os mesmos deslocamentos com a fatoração de antes."""
    m = mo.Modelo(tipo=mo.ESPACIAL, materiais=[mo.aco()], secoes=[], espessuras=[mo.Espessura("T", "Aço", 0.01)], casos=[mo.Caso("Q")], malha=mo.Malha(0.02))
    m.nova_area([(0, 0, 0), (0.2, 0, 0), (0.2, 0.1, 0), (0, 0.1, 0)])
    m.vinculos_linha = [mo.VinculoLinha(1, 4, mo.ENGASTE)]
    my = 250.0 * 1e3 * 0.1 * 0.01 ** 2 / 6
    m.cargas_ponto = [mo.CargaPonto("Q", k, (0, 0, -1.3 * my / 0.2 / 2, 0, 0, 0)) for k in (2, 3)]
    aco = {"Aço": pl.AcoPlastico(250.0, 200.0)}
    fatorou = []
    original = Frentes.fatorar
    monkeypatch.setattr(Frentes, "fatorar", lambda self, v: fatorou.append(original(self, v)) or fatorou[-1])
    novo = nl.calcular(m, "Q", aco)
    assert fatorou and None not in fatorou and novo.deformacao_plastica.max() > 1e-4
    monkeypatch.setattr(Frentes, "fatorar", lambda self, v: None)
    antes = nl.calcular(m, "Q", aco)
    assert (novo.fator, novo.parada, len(novo.trajeto)) == (antes.fator, antes.parada, len(antes.trajeto))
    assert novo.u == pytest.approx(antes.u, rel=1e-8, abs=1e-12)
    assert novo.reacoes == pytest.approx(antes.reacoes, rel=1e-8, abs=1e-8)
