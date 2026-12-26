"""S.2b2: ligações rígidas mestre–escravo no núcleo (elo rígido e diafragma). Oráculos de vigas em balanço calculados
à mão (Timoshenko & Gere, *Mechanics of Materials*, apêndice G) e equilíbrio.

Mesmas constantes do `test_solver_nucleo`: E = 2,5e7 kN/m², G = E/2,4, viga 20×50 (Iy = 2,0833e-3, Iz = 3,3333e-4),
J = 1e-3, L = 4 m.
"""
import pytest

from estructo.analitico.solver import nucleo as nu

from test_solver_nucleo import IY, IZ, J, LIVRE, PRESO, E, G, L, _el

TODOS = (True,) * 6
PLANO = (True, True, False, False, False, True)


def test_elo_rigido_na_ponta_do_balanco():
    """Balanço de L = 4 ao longo de X, ponta A em (4; 0; 0), braço rígido até B em (5,5; 0; 0) (a = 1,5), P = 10 para
    baixo em B. Em A chegam P e M = P·a: δA = PL³/3EI + PaL²/2EI, θA = PL²/2EI + PaL/EI, δB = δA + θA·a."""
    a, P = 1.5, 10.0
    p = nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0), (L + a, 0.0, 0.0)], [_el(0, 1)], restricoes={0: PRESO},
                    cargas={2: (0.0, 0.0, -P, 0.0, 0.0, 0.0)}, ligacoes=[nu.Ligacao(1, 2)])
    r = nu.resolver(p)
    ei = E * IY
    d_a = P * L ** 3 / (3 * ei) + P * a * L ** 2 / (2 * ei)
    t_a = P * L ** 2 / (2 * ei) + P * a * L / ei
    assert r.deslocamentos[1][2] == pytest.approx(-d_a, rel=1e-10)
    assert r.deslocamentos[1][4] == pytest.approx(t_a, rel=1e-10)            # giro em torno de +Y: ponta desce
    assert r.deslocamentos[2][2] == pytest.approx(-(d_a + t_a * a), rel=1e-10)
    assert r.deslocamentos[2][4] == pytest.approx(t_a, rel=1e-10)
    assert r.reacoes[0][2] == pytest.approx(P, rel=1e-12)
    assert r.reacoes[0][4] == pytest.approx(-P * (L + a), rel=1e-12)       # momento do engaste em torno de Y
    assert r.reacoes[2] == pytest.approx((0.0,) * 6, abs=1e-12)


def _dois_pilares(d=4.0, h=3.0):
    """Dois pilares de altura h em (0; 0) e (d; 0), engastados na base; topos escravos em UX, UY e RZ de um mestre em
    (d/2; 0; h), sem rigidez própria (UZ, RX e RY inativos no mestre)."""
    nos = [(0.0, 0.0, 0.0), (d, 0.0, 0.0), (0.0, 0.0, h), (d, 0.0, h), (d / 2, 0.0, h)]
    els = [_el(0, 2, v_ref=(0.0, 1.0, 0.0)), _el(1, 3, v_ref=(0.0, 1.0, 0.0))]
    return nos, els


def test_diafragma_translacao_e_giro():
    """Pilar vertical com v_ref = Y: x local = Z, z local = Y, y local = z × x = X; deslocamento em X flete em torno do
    z local (Iz) e em Y em torno do y local (Iy); rigidez do topo k = 3EI/h³ (balanço, topo com giro livre).
    Fx = 20 no mestre: cada pilar leva 10, δx = 10·h³/(3·E·Iz).
    Mz = 30 no mestre: giro θ, topos andam ±θ·d/2 em Y; Mz = 2·kY·(d/2)²·θ + 2·(GJ/h)·θ."""
    d, h = 4.0, 3.0
    nos, els = _dois_pilares(d, h)
    lig = [nu.Ligacao(4, 2, PLANO), nu.Ligacao(4, 3, PLANO)]
    ativos = {4: PLANO}
    p = nu.Problema(nos, els, {0: PRESO, 1: PRESO}, {4: (20.0, 0, 0, 0, 0, 0)}, gl_ativos=ativos, ligacoes=lig)
    r = nu.resolver(p)
    assert r.deslocamentos[4][0] == pytest.approx(10.0 * h ** 3 / (3 * E * IZ), rel=1e-10)
    assert r.deslocamentos[2][0] == pytest.approx(r.deslocamentos[4][0], rel=1e-12)
    assert r.reacoes[0][0] + r.reacoes[1][0] == pytest.approx(-20.0, rel=1e-12)
    p = nu.Problema(nos, els, {0: PRESO, 1: PRESO}, {4: (0, 0, 0, 0, 0, 30.0)}, gl_ativos=ativos, ligacoes=lig)
    r = nu.resolver(p)
    k_y = 3 * E * IY / h ** 3
    theta = 30.0 / (2 * k_y * (d / 2) ** 2 + 2 * G * J / h)
    assert r.deslocamentos[4][5] == pytest.approx(theta, rel=1e-10)
    assert r.deslocamentos[2][1] == pytest.approx(-theta * d / 2, rel=1e-10)
    assert r.deslocamentos[3][1] == pytest.approx(theta * d / 2, rel=1e-10)
    assert r.deslocamentos[2][5] == pytest.approx(theta, rel=1e-10)


def test_diafragma_nao_vincula_a_flexao_vertical():
    """Carga vertical num topo: o outro topo não sobe nem desce (o diafragma só liga UX, UY e RZ)."""
    nos, els = _dois_pilares()
    p = nu.Problema(nos, els, {0: PRESO, 1: PRESO}, {2: (0, 0, -10.0, 0, 0, 0)}, gl_ativos={4: PLANO},
                    ligacoes=[nu.Ligacao(4, 2, PLANO), nu.Ligacao(4, 3, PLANO)])
    r = nu.resolver(p)
    assert r.deslocamentos[2][2] == pytest.approx(-10.0 * 3.0 / (E * 0.1), rel=1e-10)
    assert r.deslocamentos[3][2] == pytest.approx(0.0, abs=1e-15)


def test_cadeia_de_ligacoes():
    """B segue A por elo, e A segue o mestre do diafragma em UX, UY e RZ: a substituição em cadeia dá o mesmo
    resultado que pôr B direto no mestre (em UX, UY e RZ) mais o resto pelo elo."""
    nos, els = _dois_pilares()
    nos = nos + [(0.0, 0.5, 3.0)]                       # B, a 0,5 do topo do pilar 1, sem barra
    lig = [nu.Ligacao(4, 2, PLANO), nu.Ligacao(4, 3, PLANO), nu.Ligacao(2, 5)]
    p = nu.Problema(nos, els, {0: PRESO, 1: PRESO}, {5: (20.0, 0, 0, 0, 0, 0)}, gl_ativos={4: PLANO}, ligacoes=lig)
    r = nu.resolver(p)
    assert r.reacoes[0][0] + r.reacoes[1][0] == pytest.approx(-20.0, rel=1e-12)
    # B fica a 0,5 em Y do topo do pilar 1: Fx em B dá Mz = −20·0,5 no corpo rígido do diafragma
    assert r.deslocamentos[5][0] == pytest.approx(r.deslocamentos[2][0] - r.deslocamentos[2][5] * 0.5, rel=1e-10)


@pytest.mark.parametrize("ligacoes, apoio, mensagem", [
    ([nu.Ligacao(0, 1), nu.Ligacao(2, 1)], {}, "duas ligações"),
    ([nu.Ligacao(1, 2), nu.Ligacao(2, 1)], {}, "ciclo"),
    ([nu.Ligacao(1, 0)], {0: PRESO}, "escravo"),
])
def test_ligacoes_invalidas(ligacoes, apoio, mensagem):
    p = nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0), (L, 1.0, 0.0)], [_el(0, 1)], apoio or {0: PRESO},
                    ligacoes=ligacoes)
    with pytest.raises(ValueError, match=mensagem):
        nu.resolver(p)


GRELHA = (False, False, True, True, True, False)


def test_gl_preso_e_inativo_sem_reacao():
    """Contrato do Problema (S.2a): GL inativo fica preso, sem reação, mesmo com apoio declarado nele. Barra inclinada
    de (0; 0; 0) a (4; 0; 1) com GL de grelha nos dois nós, apoio nos 6 GL em 0 e Fz = −10 em 1: só UZ, RX e RY
    reagem (Fz = 10)."""
    p = nu.Problema([(0.0, 0.0, 0.0), (4.0, 0.0, 1.0)], [_el(0, 1)], {0: PRESO}, {1: (0, 0, -10.0, 0, 0, 0)},
                    gl_ativos={0: GRELHA, 1: GRELHA})
    r = nu.resolver(p)
    assert r.reacoes[0][2] == pytest.approx(10.0, rel=1e-12)
    assert (r.reacoes[0][0], r.reacoes[0][1], r.reacoes[0][5]) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("ativos", [{0: GRELHA}, {1: GRELHA}])
def test_ligacao_entre_gl_ativo_e_inativo(ativos):
    """Mestre com UX inativo e escravo com UX ativo (ou o contrário): a restrição ou a carga sumiria; ValueError."""
    p = nu.Problema([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (5.0, 0.0, 0.0)], [_el(1, 2)], {2: PRESO},
                    {0: (5.0, 0, 0, 0, 0, 0)} if 0 not in ativos else {}, gl_ativos=ativos,
                    ligacoes=[nu.Ligacao(1, 0)])
    with pytest.raises(ValueError, match="ativo e inativo"):
        nu.resolver(p)
