"""D-2606 (23/12/2026): a conferência do resíduo (D-1443, limite 1e-6) quando a própria solução arredondada já passa dele.

Oráculo (à mão): três molas em série, do chão à ponta: k1 = 1, k2 = 1e6, k3 = 1e12, força 1 na ponta. A mesma força passa em
todas: u1 = 1, u2 = 1 + 1e-6, u3 = 1 + 1e-6 + 1e-12. A solução é essa, mas um erro de meia unidade da última casa em u3
(1,1e-16) dá na terceira linha um resíduo de 1e12 × 1,1e-16 = 1,1e-4, que é 1,1e-4 da força: mais que 1e-6 com a resposta certa.
Com o resíduo da solução em duas partes (u + correção), a conta fecha.
"""
import math

import numpy as np
import pytest
import scipy.sparse as sp

from estructo.analitico.solver import nucleo as nu

K1, K2, K3 = 1.0, 1e6, 1e12
EXATA = np.array([1.0, 1.0 + 1e-6, 1.0 + 1e-6 + 1e-12])


def _molas(k1=K1):
    return sp.csr_matrix(np.array([[k1 + K2, -K2, 0.0], [-K2, K2 + K3, -K3], [0.0, -K3, K3]]))


def _resolve_a_mao(b):
    """As forças nas molas, da ponta ao chão: N3 = b3, N2 = b2 + b3, N1 = b1 + b2 + b3."""
    u1 = (b[0] + b[1] + b[2]) / K1
    u2 = u1 + (b[1] + b[2]) / K2
    return np.array([u1, u2, u2 + b[2] / K3])


F = np.array([0.0, 0.0, 1.0])


def test_a_solucao_certa_arredondada_passa_do_limite():
    """O sintoma: a conferência de antes recusa a resposta certa com uma casa a menos."""
    x = EXATA.copy()
    x[2] = np.nextafter(x[2], 2.0)
    with pytest.raises(nu.Mecanismo, match="resíduo alto"):
        nu._conferir(_molas(), x, F)


def test_refino_aceita_e_devolve_a_solucao_a_mao():
    x = EXATA * (1.0 + 1e-9)                       # erro de fatoração
    y = nu._refinar(_molas(), x, F, _resolve_a_mao)
    assert y == pytest.approx(EXATA, rel=1e-15, abs=0.0)


def test_residuo_exato_a_mao():
    """1e12 × 2^-52 (a última casa de u3 perto de 1) = 2,220446e-4, sem arredondamento da soma dos termos de 1e12."""
    x = np.array([1.0, 1.0, 1.0 + 2.0 ** -52])
    r = nu._residuo_exato(_molas(), x, np.zeros(3), np.zeros(3))
    assert r.tolist() == [-1.0, 1e12 * 2.0 ** -52, -1e12 * 2.0 ** -52]
    # a correção na segunda parte: x + (0, 0, −2^-52) volta a (1, 1, 1)
    r = nu._residuo_exato(_molas(), x, np.array([0.0, 0.0, -2.0 ** -52]), np.zeros(3))
    assert r.tolist() == [-1.0, 0.0, 0.0]


def test_o_que_nao_fecha_continua_mecanismo():
    """Fator de outra matriz (mola do chão 100 vezes mais rígida): a correção não zera o resíduo em poucos passos."""
    def errado(b):
        u1 = (b[0] + b[1] + b[2]) / 100.0
        u2 = u1 + (b[1] + b[2]) / K2
        return np.array([u1, u2, u2 + b[2] / K3])
    with pytest.raises(nu.Mecanismo, match="resíduo alto"):
        nu._refinar(_molas(), errado(F), F, errado)


def test_sem_o_chao_continua_mecanismo():
    for metodo in nu.METODOS:
        with pytest.raises(nu.Mecanismo):
            nu._resolver_sistema(_molas(0.0), F, metodo)


def test_dentro_do_limite_nao_muda_nenhum_bit(monkeypatch):
    """Quem já passava na conferência não é refinado: a mesma solução de antes."""
    monkeypatch.setattr(nu, "_refinar", lambda *a: pytest.fail("refinou sem precisar"))
    k = sp.csr_matrix(np.array([[3.0, -1.0], [-1.0, 2.0]]))
    x, _m = nu._resolver_sistema(k, np.array([1.0, 1.0]), "superlu")
    assert x == pytest.approx([0.6, 0.8], rel=1e-15)
    assert math.isfinite(x[0])


@pytest.mark.parametrize("metodo", ["banda", "superlu"])
def test_pelo_sistema_inteiro(metodo, monkeypatch):
    """O caminho completo: com a conferência acusando o resíduo, o sistema refina com o fator guardado."""
    k = sp.csr_matrix(np.array([[3.0, -1.0], [-1.0, 2.0]]))

    def acusa(*_a):
        raise nu.ResiduoAlto("resíduo alto: sistema quase singular (mecanismo)")
    monkeypatch.setattr(nu, "_conferir", acusa)
    x, _m = nu._resolver_sistema(k, np.array([1.0, 1.0]), metodo)
    assert x == pytest.approx([0.6, 0.8], rel=1e-15)
