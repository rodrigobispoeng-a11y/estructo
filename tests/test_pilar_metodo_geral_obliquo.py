"""U.7c2 — método geral em flexão oblíqua (15.8.3.2) com a relação momento-curvatura vetorial.

Oráculos:
- lei elástica desacoplada (EIx ≠ EIy): cada direção é a viga-coluna com momentos iguais, Mmáx = M0·sec(kℓ/2) com
  k = √(N/EI) da própria direção (Timoshenko e Gere, cap. 1);
- seção quadrada duplamente simétrica com o momento a 45°: por simetria a curvatura fica paralela ao momento e o
  problema é o plano na direção β = π/4, resolvido por outro caminho de código (curva do U.4 interpolada no
  `metodo_geral` plano, em vez do equilíbrio do U.3 nó a nó);
- momento só em Mx na seção retangular: My fica nulo e o resultado é o da barra plana.
"""
import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.metodo_geral import LeiSecao, analisar_barra
from estructo.pilares.metodo_geral_obliquo import LeiElastica2D, LeiSecao2D, analisar_barra_obliqua
from estructo.pilares.pilar_padrao import ForaDoDominio


def test_elastico_desacoplado_secante_por_direcao():
    eix, eiy, ell = 2000.0, 800.0, 4.0
    n = 0.5 * math.pi ** 2 * eiy / ell ** 2
    r = analisar_barra_obliqua(LeiElastica2D(eix, eiy), n=n, comprimento=ell, mx_base=10.0, mx_topo=10.0,
                               my_base=5.0, my_topo=5.0, n_elementos=64)
    kx, ky = math.sqrt(n / eix), math.sqrt(n / eiy)
    assert r.mx[32] == pytest.approx(10.0 / math.cos(kx * ell / 2), rel=2e-4)
    assert r.my[32] == pytest.approx(5.0 / math.cos(ky * ell / 2), rel=2e-4)
    assert r.i_max == 32
    with pytest.raises(ForaDoDominio):           # acima da carga crítica da direção fraca
        analisar_barra_obliqua(LeiElastica2D(eix, eiy), n=1.1 * math.pi ** 2 * eiy / ell ** 2, comprimento=ell,
                               mx_base=1.0, mx_topo=1.0, my_base=1.0, my_topo=1.0, imperfeicao_w=0.001)


def quadrada():
    return SecaoConcreto.retangular(Concreto(30), 0.30, 0.30,
                                    [Barra(x, y, 16.0) for x in (-0.11, 0.11) for y in (-0.11, 0.11)])


def test_secao_quadrada_a_45_graus_igual_ao_plano():
    s = quadrada()
    r = analisar_barra_obliqua(LeiSecao2D(s, 600.0), n=600.0, comprimento=6.0, mx_base=30.0, mx_topo=30.0,
                               my_base=30.0, my_topo=30.0, n_elementos=8, passos=4)
    assert r.m_max[0] == pytest.approx(r.m_max[1], rel=1e-9)
    plano = analisar_barra(LeiSecao(s, 600.0, math.pi / 4), n=600.0, comprimento=6.0, m_base=30.0 * math.sqrt(2),
                           m_topo=30.0 * math.sqrt(2), n_elementos=8, passos=4)
    assert math.hypot(*r.m_max) == pytest.approx(plano.m_max, rel=1e-4)
    with pytest.raises(ValueError, match="outro N"):
        analisar_barra_obliqua(LeiSecao2D(s, 600.0), n=500.0, comprimento=6.0, mx_base=1.0, mx_topo=1.0,
                               my_base=0.0, my_topo=0.0)


def test_so_mx_na_retangular_e_recusa():
    s = SecaoConcreto.retangular(Concreto(30), 0.20, 0.50,
                                 [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)])
    r = analisar_barra_obliqua(LeiSecao2D(s, 220.0), n=220.0, comprimento=12.0, mx_base=40.0, mx_topo=40.0,
                               my_base=0.0, my_topo=0.0, n_elementos=8, passos=4)
    assert max(abs(r.my)) < 1e-9 and max(abs(r.w)) < 1e-12
    # a lei plana interpola a curva M-1/r (com 16 elementos: erro de interpolação ~1,4·10⁻⁴ com 120 pontos, 45,450;
    # 2·10⁻⁵ com 480, 45,444): com 480 pontos a diferença para o equilíbrio exato nó a nó fica bem abaixo da tolerância
    plano = analisar_barra(LeiSecao(s, 220.0, math.pi / 2, n_pontos=480), n=220.0, comprimento=12.0, m_base=40.0,
                           m_topo=40.0, n_elementos=8, passos=4)
    assert r.m_max[0] == pytest.approx(plano.m_max, rel=1e-4)
    with pytest.raises(ForaDoDominio):
        analisar_barra_obliqua(LeiSecao2D(s, 220.0), n=220.0, comprimento=12.0, mx_base=200.0, mx_topo=200.0,
                               my_base=20.0, my_topo=20.0, n_elementos=8)
