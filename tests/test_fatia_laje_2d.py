"""Fatia 2 de lajes (22/11/2026): laje maciça retangular apoiada em vigas, armada em duas direções (λ ≤ 2).

Oráculos (sem o código do Estructo):

1. Momento na grelha: laje 4,00 × 5,00 m (λ = 1,25) sobre vigas muito rígidas (20 × 300), só o peso próprio
   (2,5 kN/m²). A grelha é uma placa ortótropa de Huber (Timoshenko e Woinowsky-Krieger, *Theory of Plates and
   Shells*, 2ª ed., §86): Dx w,xxxx + 2H w,xxyy + Dy w,yyyy = q, com Dx = Dy = E h³/12 (flexão das barras, sem
   Poisson) e 2H = 2 G J / (b · divisor), J = b h³/3 (retângulo delgado, Timoshenko e Goodier, *Theory of
   Elasticity*, §109), G = E/2,4 (NBR 6118 8.2.9, ν = 0,2) e o divisor de torção das lajes do critério (TQS: 6).
   Apoiada nas quatro bordas, a solução de Navier em série dupla (mesmo livro, §30, estendida à ortótropa):
   w = Σ Σ 16 q sen(mπx/a) sen(nπy/b) / (π⁶ m n [Dx (m/a)⁴ + 2H (m/a)²(n/b)² + Dy (n/b)⁴]) e m = D·π²·(m/a)²·w no
   centro. Conferência da série: isótropa (2H = 2D), a = b e ν = 0,3 dão β = 0,0479 (tabela 8 do livro: 0,0479).
   Tolerância de 6 %, a mesma da fatia 1 (malha de 35 cm, D-131), só no divisor padrão do critério: nos extremos
   (divisor 1 ou sem torção) a grelha discreta se afasta mais da placa contínua (anotado na D-442).
   A placa isótropa (torção plena, ν = 0) dá momentos menores: a grelha do TQS fica do lado seguro.
2. Mínimas de duas direções (Tabela 19.1): positivas ρs ≥ 0,67·ρmín nas duas direções (C30: 0,67·0,150 % · 10 cm =
   1,005 cm²/m) e s ≤ mín(2h, 20 cm) nas duas (20.1).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import painel as pn
from estructo.lajes import processamento as lp
from estructo.vigas import processamento as vp
from tests.test_fatia_laje import caso


# D-378: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo", "faixas_d444", "area_de_carga_nos_eixos")


def navier(a, b, q, D=1.0, H2=2.0, nu=0.0, termos=101):
    """(m na direção de a, m na direção de b) no centro da placa apoiada a × b sob q (Timoshenko §30 e §86)."""
    ma = mb = 0.0
    for m in range(1, termos, 2):
        for n in range(1, termos, 2):
            s = math.sin(m * math.pi / 2) * math.sin(n * math.pi / 2)
            w = 16 * q * s / (math.pi ** 6 * m * n * (D * (m / a) ** 4 + H2 * (m / a) ** 2 * (n / b) ** 2
                                                      + D * (n / b) ** 4))
            ma += D * math.pi ** 2 * ((m / a) ** 2 + nu * (n / b) ** 2) * w
            mb += D * math.pi ** 2 * ((n / b) ** 2 + nu * (m / a) ** 2) * w
    return ma, mb


def test_serie_de_navier_confere_com_a_tabela_de_timoshenko():
    assert navier(1.0, 1.0, 1.0, nu=0.3)[0] == pytest.approx(0.0479, abs=0.00005)


def test_momento_da_grelha_contra_a_placa_ortotropa():
    proj, ed, ter, laje = caso(lx=4.0, ly=5.0, hv=3.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PP", cb.ELU, (("PP", 1.0),), "teste")]
    p = pn.painel(ed, ter, laje, lambda v: 0.03)
    assert not p.uma_direcao and p.direcao_principal == "y"          # vão menor (4 m) em y
    mom = es.momentos(proc, p, 0.35)
    E, h, divisor = 1.0, 0.10, 6.0                                    # E se cancela; divisor padrão do critério
    D, G, J = E * h ** 3 / 12, E / 2.4, h ** 3 / 3                     # J por metro de largura
    m_curto, m_longo = navier(4.0, 5.0, 2.5, D, 2 * G * J / divisor)
    assert mom.positivo["y"] == pytest.approx(m_curto, rel=0.06)
    assert mom.positivo["x"] == pytest.approx(m_longo, rel=0.06)
    # a placa isótropa (torção plena) dá menos: a grelha fica do lado seguro
    iso_curto, iso_longo = navier(4.0, 5.0, 2.5)
    assert mom.positivo["y"] > iso_curto and mom.positivo["x"] > iso_longo


def test_duas_direcoes_ate_as_barras():
    proj, ed, ter, laje = caso(lx=4.0, ly=5.0, carga=2.0)
    res = lp.processar_pavimento(proj, ed, ter.id)
    x = res.lajes[laje.id]
    assert x.ok, x.erro
    pos = [c for c in x.dimensionamento.camadas if c.face == dm.INFERIOR]
    assert [c.papel for c in pos] == [dm.POSITIVA_2D, dm.POSITIVA_2D]
    for c in pos:
        assert c.as_min == pytest.approx(0.67 * 0.150 / 100 * 0.10 * 1e4, rel=1e-3)    # 1,005 cm²/m
        assert c.espacamento <= min(2 * 0.10, 0.20) + 1e-9
    n1, n2 = x.armacao.posicoes[0], x.armacao.posicoes[1]
    # ponta: eixo ∓ (10 − 3,0) cm → retas 400 + 14 = 414 (y) e 500 + 14 = 514 (x); dobras h − 2c = 5
    assert (n1.direcao, n1.trechos) == ("y", [5, 414, 5]) and (n2.direcao, n2.trechos) == ("x", [4, 514, 4])   # a de cima: h − 2c − ø (22/11/2026)
