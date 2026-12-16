"""RR.34 (16/12/2026): `nucleo.MontagemGuardada` guarda a estrutura da montagem (COO → CSR) e da redução (T, GL
livres, Tᵀ·K·T) de um problema resolvido várias vezes com alguns elementos trocados. Oráculo: o próprio `resolver` sem
nada guardado, conta por conta (os bits dos deslocamentos, reações e esforços); a troca de elementos imita a grelha
não linear das flechas (só o Iy de algumas barras muda a cada iteração)."""
from __future__ import annotations

import random
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico.solver import nucleo as nu


def _grelha(nx: int = 6, ny: int = 5, ligacao: bool = False):
    """Grelha plana de vigas (z vertical), apoiada nos quatro cantos, com carga distribuída e uma carga no nó."""
    nos = [(1.7 * i, 1.3 * j, 0.0) for j in range(ny) for i in range(nx)]
    el = []
    for j in range(ny):
        for i in range(nx - 1):
            el.append(nu.Elemento(j * nx + i, j * nx + i + 1, 2.5e7, 1.0e7, 0.12, 1.6e-3, 9.0e-4, 2.0e-4,
                                  q=(0.0, 0.0, -10.0 - i)))
    for j in range(ny - 1):
        for i in range(nx):
            el.append(nu.Elemento(j * nx + i, (j + 1) * nx + i, 2.5e7, 1.0e7, 0.10, 1.2e-3, 8.0e-4, 1.5e-4,
                                  q=(0.0, 0.0, -7.5)))
    cantos = (0, nx - 1, (ny - 1) * nx, ny * nx - 1)
    restricoes = {c: (True,) * 6 for c in cantos}
    ligacoes = []
    if ligacao:
        # um nó fora da grelha, preso a um nó do meio por um elo rígido, com uma barra até outro canto
        nos.append((1.7 * 2 + 0.4, 1.3 * 2 + 0.3, 0.0))
        ligacoes.append(nu.Ligacao(mestre=2 * nx + 2, escravo=len(nos) - 1))
        el.append(nu.Elemento(len(nos) - 1, 2 * nx + 4, 2.5e7, 1.0e7, 0.08, 6.0e-4, 5.0e-4, 1.0e-4))
    return nu.Problema(nos=nos, elementos=el, restricoes=restricoes, cargas={nx + 2: (0, 0, -30.0, 0, 0, 0)},
                       molas={nx * 2: (0, 0, 5.0e3, 0, 0, 0)}, ligacoes=ligacoes)


def _bits(r: nu.Resultado):
    return (np.array(r.deslocamentos).tobytes(), np.array(r.reacoes).tobytes(), np.array(r.esforcos).tobytes(),
            np.array(r.deslocamentos_locais).tobytes())


def _sequencia(p: nu.Problema, iteracoes: int = 8, semente: int = 7, troca=None):
    """(guardado, sem nada guardado) de cada iteração, trocando o Iy de algumas barras como a grelha não linear."""
    rnd = random.Random(semente)
    g = nu.MontagemGuardada()
    elementos = list(p.elementos)
    dados = nu.dados_dos_elementos(p)
    saidas = []
    for it in range(iteracoes):
        if it:
            for k in rnd.sample(range(len(elementos)), 5):
                el = elementos[k]
                elementos[k] = troca(el, it) if troca else replace(el, iy=el.iy * rnd.uniform(0.3, 1.0))
                dados[k] = nu._Dados(elementos[k], p.nos)
        pk = replace(p, elementos=list(elementos))
        com = nu.resolver_parcial(pk, "auto", list(dados), g).resultado()
        sem = nu.resolver(pk, "auto")
        saidas.append((_bits(com), _bits(sem)))
    return g, saidas


@pytest.mark.parametrize("metodo", ["auto", "superlu"])
def test_grelha_sem_ligacao_igual_bit_a_bit(metodo):
    p = _grelha()
    g, saidas = _sequencia(p)
    assert all(a == b for a, b in saidas)
    assert g._csr[4] is not None, "a permutação COO → CSR conferida fica ligada"
    assert g._mapa, "sem ligação rígida, Tᵀ·K·T vira um índice guardado"


def test_grelha_com_ligacao_igual_bit_a_bit():
    g, saidas = _sequencia(_grelha(ligacao=True))
    assert all(a == b for a, b in saidas)
    assert g._csr[4] is not None
    assert g._mapa is False, "com ligação rígida, Tᵀ·K·T se faz pela scipy (T guardada)"


def test_zeros_de_k_mudam_e_o_resultado_continua_igual():
    """Torção zerada numa barra: o termo de K que só ela fazia vira zero (a redução da scipy o tira); o índice
    guardado não vale mais e a redução se refaz."""
    def troca(el, it):
        return replace(el, jt=0.0 if it % 2 else 2.0e-4)
    g, saidas = _sequencia(_grelha(), troca=troca)
    assert all(a == b for a, b in saidas)


def test_problema_com_outra_estrutura_refaz_a_estrutura():
    """A mesma `MontagemGuardada` com outro problema (outros nós e elementos) dá o resultado desse problema."""
    g = nu.MontagemGuardada()
    for p in (_grelha(), _grelha(7, 4), _grelha(ligacao=True), _grelha()):
        com = nu.resolver_parcial(p, "auto", nu.dados_dos_elementos(p), g).resultado()
        assert _bits(com) == _bits(nu.resolver(p, "auto"))


def test_permutacao_coo_csr_igual_a_da_scipy():
    import scipy.sparse as sp
    rnd = np.random.default_rng(3)
    n = 40
    lin = rnd.integers(0, n, 3000)
    col = rnd.integers(0, n, 3000)
    vals = rnd.normal(size=3000) * 10.0 ** rnd.integers(-8, 8, 3000)
    K = sp.coo_matrix((vals, (lin, col)), shape=(n, n)).tocsr()
    perm, inicio, resto, seg, indices, indptr = nu._permutacao_coo_csr(lin, col, n)
    dado = vals[perm]
    soma = dado[inicio]
    np.add.at(soma, seg, dado[resto])
    assert np.array_equal(indices, K.indices) and np.array_equal(indptr, K.indptr)
    assert soma.tobytes() == K.data.tobytes()
