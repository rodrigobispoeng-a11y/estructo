"""IU.F16 (05/12/2026, desempenho): seções de mesmo conteúdo (concreto, anéis, barras e aço, desconto) dividem os dados
da integração e a memória dos planos de ruína; o dimensionamento dos pilares monta uma seção nova para cada arranjo de
cada lance. Otimização que não muda nenhum valor; oráculo: a conta numa seção sem memória dividida (a memória por
conteúdo esvaziada antes), comparada bit a bit."""
import math

import numpy as np
import pytest

from estructo.concreto.secao import elu
from estructo.concreto.secao import integracao as ig
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Aco, Concreto


@pytest.fixture(autouse=True)
def _limpo():
    ig._POR_CONTEUDO.clear()
    yield
    ig._POR_CONTEUDO.clear()


def _secao(fck=30.0, phi=16.0, dx=0.0):
    aco = Aco()
    barras = [Barra(x + dx, y, phi, aco) for x in (-0.13, 0.0, 0.13) for y in (-0.23, 0.23)]
    return SecaoConcreto.retangular(Concreto(fck=fck), 0.35, 0.60, barras)


def test_mesmo_conteudo_divide_a_memoria_com_os_mesmos_valores():
    a = _secao()
    valores = {(th, t): elu._ruina(a, float(th), t) for th in np.linspace(0.0, 2 * math.pi, 5) for t in (0.3, 1.5, 2.8)}
    n_alvo = 0.4 * elu.limites_normal(a)[1]
    t_a = elu._t_para_normal(a, 0.7, n_alvo)
    b = _secao()                                          # outra instância, mesmo conteúdo
    assert ig.memoria(b) is ig.memoria(a)
    assert elu._t_para_normal(b, 0.7, n_alvo) == t_a
    ig._POR_CONTEUDO.clear()                              # oráculo: seção nova sem memória dividida
    c = _secao()
    assert ig.memoria(c) is not ig.memoria(a)
    for (th, t), v in valores.items():
        assert elu._ruina(c, float(th), t) == v
    assert elu._t_para_normal(c, 0.7, n_alvo) == t_a


@pytest.mark.parametrize("outra", [lambda: _secao(fck=35.0), lambda: _secao(phi=20.0), lambda: _secao(dx=0.01)])
def test_conteudo_diferente_nao_divide(outra):
    a = _secao()
    elu._ruina(a, 0.3, 1.2)
    assert ig.memoria(outra()) is not ig.memoria(a)
