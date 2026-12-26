"""S.3a: carga concentrada na barra (força e momento) no núcleo do solver. Oráculos de vigas (Timoshenko & Gere,
*Mechanics of Materials*, apêndice G; Gere & Goodno, *Mechanics of Materials*, 8.ª ed., tabelas G-1 e G-2), calculados à
mão em cada teste. Constantes do `test_solver_nucleo`: viga 20×50 ao longo de X, v_ref = Z, L = 4.
"""
import pytest

from estructo.analitico.solver import nucleo as nu

from test_solver_nucleo import IY, IZ, L, PRESO, E, G, _el

A_, B_ = 1.5, L - 1.5
APOIO_I = (True, True, True, True, False, False)        # apoio de garfo: torção presa, flexão livre
APOIO_J = (False, True, True, True, False, False)


def _biapoiada(f=(0.0, 0.0, 0.0), m=(0.0, 0.0, 0.0), a=A_):
    p = nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0)], [_el(0, 1, pontuais=((a, f, m),))],
                    {0: APOIO_I, 1: APOIO_J})
    return nu.resolver(p)


def test_forca_vertical_na_biapoiada():
    """P = 12 para baixo a a = 1,5 (b = 2,5): R_i = Pb/L = 7,5, R_j = Pa/L = 4,5; giro na ponta i
    θ_i = Pab(L + b)/(6EIL) (desce à direita: +θy)."""
    P = 12.0
    r = _biapoiada((0.0, 0.0, -P))
    assert r.reacoes[0][2] == pytest.approx(P * B_ / L, rel=1e-12)
    assert r.reacoes[1][2] == pytest.approx(P * A_ / L, rel=1e-12)
    assert r.deslocamentos[0][4] == pytest.approx(P * A_ * B_ * (L + B_) / (6 * E * IY * L), rel=1e-10)


def test_forca_horizontal_na_biapoiada():
    """P = 12 em +Y no mesmo ponto: mesma conta com Iz; θz na ponta i = +Pab(L + b)/(6EIzL)."""
    P = 12.0
    r = _biapoiada((0.0, P, 0.0))
    assert r.reacoes[0][1] == pytest.approx(-P * B_ / L, rel=1e-12)
    assert r.deslocamentos[0][5] == pytest.approx(P * A_ * B_ * (L + B_) / (6 * E * IZ * L), rel=1e-10)


def test_momento_concentrado_na_biapoiada():
    """M0 = 10 em torno de +Y a a = 1,5 (b = 2,5). Reações: binário vertical ±M0/L (equilíbrio abaixo). Giro na ponta
    i: |θ_i| = |M0·(L² − 3b²)|/(6EIL) (Gere & Goodno, tabela G-2, viga simples com momento concentrado)."""
    M0 = 10.0
    r = _biapoiada(m=(0.0, M0, 0.0))
    # equilíbrio em torno de Y no nó i: M0 + (L, 0, 0) × (0, 0, Rz_j) = M0 − L·Rz_j = 0  →  Rz_j = M0/L
    assert r.reacoes[1][2] == pytest.approx(M0 / L, rel=1e-12)
    assert r.reacoes[0][2] == pytest.approx(-M0 / L, rel=1e-12)
    assert abs(r.deslocamentos[0][4]) == pytest.approx(abs(M0 * (L ** 2 - 3 * B_ ** 2)) / (6 * E * IY * L), rel=1e-10)


def test_balanco_com_momento_e_axial_e_torcao():
    """Balanço engastado em 0: momento M0 = 10 em torno de +Y a a = 1,5 gira tudo além de a de θ = M0·a/EI e a ponta
    desce M0·a·(L − a/2)/EI; força axial N = 20 a a: reação −20 e ponta com Na/EA; torque T = 5 a a: θx = Ta/GJ."""
    M0, N, T = 10.0, 20.0, 5.0
    p = nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0)], [_el(0, 1, pontuais=((A_, (N, 0, 0), (T, M0, 0)),))],
                    {0: PRESO})
    r = nu.resolver(p)
    assert r.deslocamentos[1][4] == pytest.approx(M0 * A_ / (E * IY), rel=1e-10)
    assert r.deslocamentos[1][2] == pytest.approx(-M0 * A_ * (L - A_ / 2) / (E * IY), rel=1e-10)
    assert r.deslocamentos[1][0] == pytest.approx(N * A_ / (E * 0.1), rel=1e-10)
    assert r.deslocamentos[1][3] == pytest.approx(T * A_ / (G * 1.0e-3), rel=1e-10)
    assert r.reacoes[0][0] == pytest.approx(-N, rel=1e-12)


def test_biengastada_momento_de_engastamento():
    """Biengastada com P a a: M_i = Pab²/L², M_j = Pa²b/L² (esforços nas pontas da barra, eixos locais)."""
    P = 12.0
    p = nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0)], [_el(0, 1, pontuais=((A_, (0, 0, -P), (0, 0, 0)),))],
                    {0: PRESO, 1: PRESO})
    r = nu.resolver(p)
    assert abs(r.esforcos[0][4]) == pytest.approx(P * A_ * B_ ** 2 / L ** 2, rel=1e-10)
    assert abs(r.esforcos[0][10]) == pytest.approx(P * A_ ** 2 * B_ / L ** 2, rel=1e-10)


def test_carga_concentrada_fora_da_barra():
    with pytest.raises(ValueError, match="fora do trecho"):
        _biapoiada((0.0, 0.0, -1.0), a=L + 0.1)


def test_igual_a_dividir_a_barra_no_ponto():
    """Barra inclinada com offsets e v_ref oblíquo: a carga concentrada a a do início do trecho deformável dá o mesmo
    que dividir o trecho em a e pôr a força e o momento no nó novo (as funções de forma são exatas)."""
    import numpy as np
    xi, xj = np.array([0.0, 0.0, 0.0]), np.array([3.0, 2.0, 1.5])
    oi, oj = np.array([0.1, 0.0, 0.0]), np.array([0.0, -0.1, 0.0])
    a_, b_ = xi + oi, xj + oj
    a = 0.4 * np.linalg.norm(b_ - a_)
    ponto = a_ + (b_ - a_) * a / np.linalg.norm(b_ - a_)
    f, m = (3.0, -5.0, -12.0), (2.0, 4.0, -1.0)
    kw = dict(v_ref=(0.2, 0.1, 1.0))
    p1 = nu.Problema([tuple(xi), tuple(xj)], [_el(0, 1, offset_i=tuple(oi), offset_j=tuple(oj),
                                                    pontuais=((a, f, m),), **kw)], {0: PRESO})
    p2 = nu.Problema([tuple(xi), tuple(ponto), tuple(xj)],
                     [_el(0, 1, offset_i=tuple(oi), **kw), _el(1, 2, offset_j=tuple(oj), **kw)], {0: PRESO},
                     {1: f + m})
    r1, r2 = nu.resolver(p1), nu.resolver(p2)
    assert r1.deslocamentos[1] == pytest.approx(r2.deslocamentos[2], rel=1e-9)
    assert r1.reacoes[0] == pytest.approx(r2.reacoes[0], rel=1e-9)
