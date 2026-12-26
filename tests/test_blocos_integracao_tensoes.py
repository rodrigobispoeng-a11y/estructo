"""Q.5g B4: tirante pela integração das tensões do sólido (`integracao.tirantes`).

Oráculo à mão (resistência dos materiais, seção retangular com tensão linear, Timoshenko e Gere, Mecânica dos
Sólidos, flexão simples): bloco esbelto 4,00 × 0,40 × 0,40 sobre 4 estacas ø15 rígidas em x = ±1,80 e y = ±0,10 (o sólido recusa 2 estacas,
D-210; por simetria cada par dá 100 kN), pilar 40 × 40 no
centro com N = 200 kN, sem peso próprio. Reações 100 kN cada. Na seção x = 0,90 (a mais de h/4 do pilar e das
estacas: 0,90 − 0,20 e 1,80 − 0,075 − 0,90), M = 100·(1,80 − 0,90) = 90 kN·m; com σ linear, a tração é o triângulo abaixo da linha neutra:
T = σmáx·b·(h/2)/2 e M = σmáx·b·h²/6, então T = 1,5·M/h = 1,5·90/0,40 = 337,5 kN. Tolerância 3 % (a mesma da viga
de Timoshenko em `test_blocos_solido`). As = T/fyd = 337,5/434,78 MPa = 7,76 cm².
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import integracao as ig
from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo


def _viga():
    est = tuple(Estaca(f"E{i}", x, y, 0.15) for i, (x, y) in
                enumerate([(-1.8, -0.1), (1.8, -0.1), (1.8, 0.1), (-1.8, 0.1)], 1))
    return Bloco("V", ((-2.0, -0.2), (2.0, -0.2), (2.0, 0.2), (-2.0, 0.2)), 0.40, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.40)),), fck=30.0)


@pytest.fixture(scope="module")
def viga():
    b = _viga()
    r = so.calcular(b, Carregamento("c", {"P1": Esforcos(N=200.0)}, False, 1.0), passo=0.05, extras=([0.9], []))
    return b, r


def test_tracao_do_fundo_a_mao(viga):
    _b, r = viga
    s = so.secao(r, "x", 0.9)
    assert s.momento == pytest.approx(90.0, rel=1e-3)          # estática
    assert s.tracao_inferior == pytest.approx(337.5, rel=0.03)


def test_tirante_da_direcao_e_as(viga):
    b, r = viga
    t = next(t for t in ig.tirantes(r, b) if t.eixo == "x" and t.faixa is None)
    # a maior tração fica na seção mais perto do pilar que a varredura aceita (h/4 = 0,10 da face, x = 0,30)
    assert t.posicao == pytest.approx(0.30, abs=0.051)
    M = 100.0 * (1.8 - t.posicao)
    assert t.T == pytest.approx(1.5 * M / 0.40, rel=0.05)
    assert t.As == pytest.approx(t.T / (500e3 / 1.15))


def test_faixas_de_influencia_a_mao():
    """6 estacas em y = ±0,6 num bloco de y = −0,95 a 0,95: faixas [−0,95; 0] e [0; 0,95] para as barras em x; em x =
    −1,2, 0 e 1,2 num bloco de −1,55 a 1,55: [−1,55; −0,6], [−0,6; 0,6], [0,6; 1,55] para as barras em y."""
    est = tuple(Estaca(f"E{i}", x, y, 0.40) for i, (x, y) in
                enumerate([(x, y) for y in (-0.6, 0.6) for x in (-1.2, 0.0, 1.2)], 1))
    b = Bloco("B", ((-1.55, -0.95), (1.55, -0.95), (1.55, 0.95), (-1.55, 0.95)), 0.6, est,
              (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.5, 0.2)),))
    assert ig.faixas(b, "x") == [(-0.6, (-0.95, 0.0)), (0.6, (0.0, 0.95))]
    assert ig.faixas(b, "y") == [(-1.2, (-1.55, -0.6)), (0.0, (-0.6, 0.6)), (1.2, (0.6, 1.55))]


def test_quadro_b3_b2_b4(viga):
    """Q.5g2: o B4 (sólido) ao lado do B3 e do B2. A maior tração do fundo cai na seção válida mais perto do pilar,
    x = 0,30 (a h/4 = 0,10 da face do pilar em 0,20): M = 100·(1,80 − 0,30) = 150 kN·m, T = 1,5·150/0,40 = 562,5 kN
    com σ linear, As = 562,5/434,78 = 12,94 cm² (3 %). Cada faixa (uma linha de estacas, y = ±0,10, limites no meio
    entre as linhas) leva metade. Em y não há seção longe do pilar e das estacas: B4 sem As em y, com a nota. B3 e B2
    são os do Q.8b2 na base da treliça (só cargas dos pilares, R2)."""
    from estructo.fundacoes.blocos import comparacao as cmp
    from estructo.fundacoes.blocos import reacoes as rc
    b, r = viga
    b3, b2, b4 = cmp.quadro_armaduras(b, Carregamento("c", {"P1": Esforcos(N=200.0)}, False, 1.0), r)
    assert b4.as_x == pytest.approx(562.5 / (500 / 1.15 / 10), rel=0.03)
    assert b4.as_y is None and any("em y" in n for n in b4.notas)
    assert sum("faixa da linha x" in n for n in b4.notas) == 2
    carga = Carregamento("c", {"P1": Esforcos(N=200.0)}, False, 1.0)
    from estructo.fundacoes.blocos import bielas as bt
    reac = rc.rigido_6gl(b, carga)
    ref3, ref2 = cmp.armadura_inferior(b, carga, bt.resolver(bt.montar(b, carga, reac), b), reac)
    assert (b3.as_x, b2.as_x) == (pytest.approx(ref3.as_x), pytest.approx(ref2.as_x))
