"""PG.66 (24/12/2026): a montagem do sólido do bloco grande sem as cópias inteiras da rigidez na memória. Oráculo: as mesmas
contas feitas de uma vez pelo scipy, bit a bit."""
import numpy as np
import pytest
from scipy import sparse

from estructo.fundacoes.blocos import flexivel as fl
from estructo.fundacoes.blocos import solido as so
from tests.test_blocos_solido_rapido_pg61 import _bloco


def _iguais(a, b):
    a, b = a.tocsr(), b.tocsr()
    a.sort_indices()
    b.sort_indices()
    assert a.shape == b.shape
    assert np.array_equal(a.indptr, b.indptr) and np.array_equal(a.indices, b.indices)
    assert a.data.tobytes() == b.data.tobytes()


@pytest.mark.parametrize("termos", [40000, 37])                       # poucas faixas e muitas
def test_congruente_igual_ao_produto_inteiro(monkeypatch, termos):
    monkeypatch.setattr(so, "TERMOS_POR_FAIXA", termos)
    s = so.preparar(_bloco(), 0.15)
    Z = so.base_grossa(s)
    _iguais(so._congruente(s.T, s.K), s.T.T @ s.K @ s.T)
    _iguais(so._congruente(Z, s.Kr), Z.T @ s.Kr @ Z)


def test_empilhar_igual_ao_vstack_e_gasta_a_lista():
    faixas = [sparse.random(n, 30, 0.2, format="csr", random_state=n) for n in (5, 1, 12)] + [sparse.csr_matrix((3, 30))]
    esperado = sparse.vstack(faixas, format="csr")
    _iguais(so._empilhar(faixas, 30), esperado)
    assert faixas == []


def test_lotes_saem_da_memoria_durante_a_soma(monkeypatch):
    monkeypatch.setattr(so, "LINHAS_POR_FAIXA", 300)
    vistos, somar = [], so._somar_lotes
    monkeypatch.setattr(so, "_somar_lotes", lambda lotes, n: (vistos.append(lotes), somar(lotes, n))[1])
    so.rigidez_global(so.montar(_bloco(), 0.15), 2.7e7, 0.2)
    assert vistos[0] and all(lote is None for lote in vistos[0])


def test_rigidez_solta_depois_dos_unitarios_e_combinacao_igual():
    from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos
    b = _bloco()
    carga = Carregamento("ELU 1", {"P1": Esforcos(N=900.0, Mx=20.0)}, True, 1.4)
    env = fl.calcular_varios(b, [carga], 0.15)
    assert env.sistema.K is None and env.sistema.Kr is None and env.sistema._grosso is None
    um = fl.calcular(b, carga, 0.15)
    r = env.solido("ELU 1")                                           # o campo sai sem a rigidez
    assert np.allclose(r.u, um.solido.u, rtol=0, atol=1e-9 * abs(um.solido.u).max())
    assert env.resultados[0].direcoes["x"].as_inf == pytest.approx(um.direcoes["x"].as_inf, rel=1e-9)
