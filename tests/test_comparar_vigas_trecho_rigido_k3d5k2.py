"""K.3d5k2 (D-1078): a comparação de vigas com o TQS lê o vão entre as pontas do trecho rígido da viga dentro do pilar.

Com `grelha_trecho_rigido_vigas`, o diagrama da viga não tem estações entre a ponta do elo rígido (face − 0,3·h) e o
eixo do apoio. O TQS mede o vão entre os eixos efetivos de apoio (DEPEV), que no .GRE são as mesmas pontas (barras de
seção 1). Antes, o comparador lia o cortante no eixo do pilar, interpolado no meio do buraco (Vk de 6 a 12 kN contra
36 a 44 do TQS, R4e e R4f da ponte).

Oráculo à mão: pilar-parede de s = 4,00 a 6,00 (eixo 5,00), viga de h = 0,50 → pontas em 4,00 + 0,15 = 4,15 e
6,00 − 0,15 = 5,85. Diagrama ELU com V = −40 kN até 4,15 e +30 kN a partir de 5,85: a reação é o salto entre as pontas,
30 − (−40) = 70 kN; ÷ γf 1,4 = 50 kN. O vão 1 (eixo do apoio de 0,00 a 0,20, sem trecho rígido: estação no eixo 0,10)
vai de 0,10 a 4,15.
"""
from types import SimpleNamespace

import pytest

from estructo.tqs import comparar_vigas as cv
from estructo.vigas.esforcos import ELU, SOLVER, DiagramaViga, EsforcoViga

P1 = SimpleNamespace(nome="P1", s0=0.0, s1=0.20)
P6 = SimpleNamespace(nome="P6", s0=4.0, s1=6.0)
P8 = SimpleNamespace(nome="P8", s0=9.80, s1=10.0)
XS = (0.10, 2.0, 4.15, 5.85, 8.0, 9.90)
D = DiagramaViga("ELU1", ELU, XS, (0.0, 20.0, -30.0, -25.0, 15.0, 0.0), (30.0, 0.0, -40.0, 30.0, 0.0, -25.0))


def test_pontas_do_trecho_rigido():
    assert cv._pontas_rigidas(XS, P6) == (4.15, 5.85)
    assert cv._pontas_rigidas(XS, P1) is None             # estação no eixo: sem trecho rígido
    vao1 = SimpleNamespace(apoio_esq=P1, apoio_dir=P6, s0=0.0, s1=5.0)
    vao2 = SimpleNamespace(apoio_esq=P6, apoio_dir=P8, s0=5.0, s1=9.9)
    assert cv._trecho_eixo(vao1, XS) == pytest.approx((0.10, 4.15))
    assert cv._trecho_eixo(vao2, XS) == pytest.approx((5.85, 9.90))
    assert cv._trecho_eixo(vao1) == pytest.approx((0.10, 5.0))   # sem o diagrama: eixo a eixo, como antes


def test_reacao_pelo_salto_entre_as_pontas():
    vp = SimpleNamespace(entrada=SimpleNamespace(apoios=[P6]), esforco=EsforcoViga("v", SOLVER, (D,)))
    assert cv._reacoes_estructo(vp, 1.4)["P6"][0] == pytest.approx((50.0, 50.0))


def test_reacao_no_apoio_extremo_com_o_diagrama_comecando_no_pilar():
    """VI.10b (obra real, V102 de um vão só com R ≈ 0 contra 103 e 118 kN do TQS): o diagrama começa na ponta da viga
    dentro do pilar extremo (s = 0, face externa) com o mesmo cortante da ponta do trecho rígido (0,21). As «pontas»
    do salto são a ponta da viga e a do trecho rígido; do lado de fora da viga o cortante é zero, então o salto é
    V(0,21) − 0. À mão: P3 de 0,00 a 0,30, V = 42 kN → 42 ÷ 1,4 = 30 kN; P4 de 4,70 a 5,00, V = −28 kN → 0 − (−28) =
    28 ÷ 1,4 = 20 kN."""
    p3 = SimpleNamespace(nome="P3", s0=0.0, s1=0.30)
    p4 = SimpleNamespace(nome="P4", s0=4.70, s1=5.0)
    xs = (0.0, 0.21, 2.5, 4.79, 5.0)
    d = DiagramaViga("ELU1", ELU, xs, (0.0, -8.0, 40.0, -6.0, 0.0), (42.0, 42.0, 7.0, -28.0, -28.0))
    vp = SimpleNamespace(entrada=SimpleNamespace(apoios=[p3, p4]), esforco=EsforcoViga("v", SOLVER, (d,)))
    r = cv._reacoes_estructo(vp, 1.4)
    assert r["P3"][0] == pytest.approx((30.0, 30.0))
    assert r["P4"][0] == pytest.approx((20.0, 20.0))


def test_reacao_com_a_barra_do_portico_comecando_dentro_do_pilar_e_estacao_alem_da_face():
    """VI.10b (obra real, 5ª rodada: V102 de um vão com R ≈ 0 contra 103 e 118 kN do TQS, pelos esforços do pórtico):
    a barra começa dentro do pilar extremo, antes do eixo (P3 de −0,07 a 0,33, eixo 0,13; 1ª estação 0,045) e a
    estação seguinte já passa da face (0,379), então não há estação no eixo nem as duas pontas dentro do apoio. O
    cortante interpolado no eixo é o mesmo dos dois lados e a reação saía zero. O salto é entre as estações vizinhas ao
    eixo, com zero do lado de fora da viga. À mão: P3 → V(0,379⁻) − 0 = 170 kN ÷ 1,4 = 121,43 kN; P4 de 6,87 a 7,27
    (eixo 7,07), estações 6,861 e 7,155 (última) → 0 − V(6,861⁺) = 0 − (−207) = 207 ÷ 1,4 = 147,86 kN."""
    p3 = SimpleNamespace(nome="P3", s0=-0.07, s1=0.33)
    p4 = SimpleNamespace(nome="P4", s0=6.87, s1=7.27)
    xs = (0.045, 0.379, 0.379, 3.5, 6.861, 7.155)
    v = (172.0, 170.0, 169.0, -20.0, -207.0, -209.0)
    d = DiagramaViga("ELU1", ELU, xs, (0.0,) * 6, v)
    vp = SimpleNamespace(entrada=SimpleNamespace(apoios=[p3, p4]), esforco=EsforcoViga("v", SOLVER, (d,)))
    r = cv._reacoes_estructo(vp, 1.4)
    assert r["P3"][0] == pytest.approx((170.0 / 1.4, 170.0 / 1.4))
    assert r["P4"][0] == pytest.approx((207.0 / 1.4, 207.0 / 1.4))
