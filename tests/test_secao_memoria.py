"""Memória das integrações da seção (desempenho do dimensionamento dos pilares, 24/11/2026).

O cache não pode mudar nenhum valor: cada resultado guardado tem de ser igual, bit a bit, à conta direta, e trocar o
concreto, um anel ou as barras da seção tem de jogar fora o que foi guardado."""
import math

import numpy as np
import pytest

from estructo.concreto.secao import elu
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.integracao import PlanoDeformacao, esforcos, memoria, resultantes
from estructo.concreto.secao.materiais import Aco, Concreto


def _secao(fck=30.0, phi=16.0):
    aco = Aco()
    barras = [Barra(x, y, phi, aco) for x in (-0.13, 0.0, 0.13) for y in (-0.23, 0.23)]
    return SecaoConcreto.retangular(Concreto(fck=fck), 0.35, 0.60, barras)


def _direto(secao, theta, t):
    """A conta sem memória: uma seção nova, igual, a cada chamada."""
    nova = SecaoConcreto(secao.concreto, [a.copy() for a in secao.contornos], [a.copy() for a in secao.furos],
                         list(secao.barras), secao.descontar_concreto_nas_barras)
    return resultantes(nova, elu.plano_de_ruina(nova, theta, t))


@pytest.mark.parametrize("fck", [30.0, 70.0])
def test_plano_de_ruina_guardado_e_igual_a_conta_direta(fck):
    s = _secao(fck)
    for theta in np.linspace(0.0, 2 * math.pi, 7):
        for t in (0.0, 0.4, 1.0, 1.7, 2.0, 2.6, 3.0):
            primeiro = elu._ruina(s, float(theta), t)
            assert elu._ruina(s, float(theta), t) is primeiro          # a segunda vem da memória
            assert primeiro == _direto(s, float(theta), t)


def test_aproveitamentos_iguais_com_e_sem_memoria():
    s = _secao()
    momentos = [(80.0, 20.0), (-35.0, 60.0), (0.0, -90.0), (10.0, 0.0)]
    com = elu.aproveitamentos_n_constante(s, 900.0, momentos)
    com_de_novo = elu.aproveitamentos_n_constante(s, 900.0, momentos)       # tudo já guardado
    sem = [elu.aproveitamento_n_constante(_secao(), 900.0, mx, my) for mx, my in momentos]   # seções novas
    assert com == com_de_novo == sem


def test_trocar_barras_concreto_ou_anel_descarta_a_memoria():
    s = _secao()
    antes = elu._ruina(s, 0.3, 2.5)
    s.barras = [Barra(b.x, b.y, 20.0, b.aco) for b in s.barras]             # armadura maior
    depois = elu._ruina(s, 0.3, 2.5)
    assert depois != antes and depois == _direto(s, 0.3, 2.5)
    s.concreto = Concreto(fck=40.0)
    assert elu._ruina(s, 0.3, 2.5) == _direto(s, 0.3, 2.5) != depois
    s.contornos = [s.contornos[0] * 1.1]
    assert elu._ruina(s, 0.3, 2.5) == _direto(s, 0.3, 2.5)


def test_integracao_com_lados_guardados_igual_ao_lado_a_lado():
    """Oráculo independente da integração: fibras de 2 mm (`esforcos_por_fibras` faz a conta sem Green)."""
    from estructo.concreto.secao.integracao import esforcos_por_fibras
    s = _secao()
    p = PlanoDeformacao(0.001, 0.004, -0.002)
    r = resultantes(s, p)
    f = esforcos_por_fibras(s, p, lado=0.002)
    assert r == pytest.approx((f.n, f.mx, f.my), rel=2e-3)
    e = esforcos(s, p)
    assert (e.n, e.mx, e.my) == pytest.approx(r, rel=1e-12)


def test_memoria_tem_limite():
    s = _secao()
    mem = memoria(s)
    mem.update({("x", k): k for k in range(elu._MEMORIA_MAX + 1)})
    elu._ruina(s, 0.1, 1.0)
    assert len(mem) <= 2            # recomeçou: só a faixa e o plano desta chamada
