"""U.12a — dados das vistas da interação do pilar (superfície, curvas 2D e pontos com a 2ª ordem).

Oráculos (cálculo à mão no próprio teste, independentes do código da seção):
- limites de N: compressão uniforme εc2 = 2‰ com 0,85·fcd na área de concreto descontadas as barras e o aço a
  Es·2‰ = 420 MPa (abaixo de fyd); tração uniforme com o aço escoado, −As·fyd (17.2.2, 8.2.10.1, 8.3.6);
- momento resistente em flexão simples (N = 0) da seção 30×30 com 4φ20 e C30: equilíbrio da seção achado por
  bisseção na profundidade x da linha neutra, com o concreto integrado por quadratura (scipy.integrate.quad) na
  parábola-retângulo e o domínio 2 (aço a 10‰) ou 3 (εcu = 3,5‰) escolhido pela deformação do topo;
- aproveitamento a N constante (D-224) de um ponto na metade do momento resistente: 0,5 pela definição;
- corte N-M da malha: os vértices do corte estão sobre a superfície (aproveitamento 1 a menos do erro da corda
  da malha, por dentro) e o polígono fica a menos de 5 % do momento resistente exato no mesmo N (requisito de
  desenho, fixado antes de medir). Entre vértices não se exige "por dentro": a superfície do ELU não é convexa na
  passagem do domínio 1 para o 2 (achado no U.12a: em N = −400 kN o MR exato fica 0,31 kN·m abaixo da média de N = −500 e −300).
"""
import math

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.optimize import brentq

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.concreto.secao.elu import aproveitamento_n_constante, momento_resistente
from estructo.pilares.vista import beta_do_ponto, cena_interacao, corte_n_m, curva_mx_my_fechada, momento_na_direcao

B = H = 0.30
AS1 = math.pi * 0.020 ** 2 / 4
FCD = 30_000 / 1.4
FYD = 500e3 / 1.15


def secao():
    return SecaoConcreto.retangular(Concreto(30), B, H, [Barra(x, y, 20.0) for x in (-0.11, 0.11)
                                                          for y in (-0.11, 0.11)])


def sig_c(e):                                      # parábola-retângulo, n = 2 (C30), 0,85·fcd
    if e <= 0.0:
        return 0.0
    return 0.85 * FCD * (1.0 - (1.0 - min(e / 2e-3, 1.0)) ** 2)


def sig_s(e):
    return max(-FYD, min(FYD, 210e6 * e))


def mrd_flexao_simples():
    """MRd em N = 0 com o topo (+y) comprimido; z é a profundidade a partir do topo."""
    barras = [(0.04, 2 * AS1), (0.26, 2 * AS1)]

    def deformacao(x):
        e_top = 0.010 * x / (0.26 - x)              # domínio 2: aço inferior a 10‰
        if e_top > 0.0035:
            e_top = 0.0035                          # domínio 3: εcu
        return lambda z: e_top * (1.0 - z / x)

    def esforcos(x):
        eps = deformacao(x)
        nc = B * quad(lambda z: sig_c(eps(z)), 0.0, min(x, H))[0]
        mc = B * quad(lambda z: sig_c(eps(z)) * (H / 2 - z), 0.0, min(x, H))[0]
        n = nc + sum(a * (sig_s(eps(z)) - sig_c(eps(z))) for z, a in barras)
        m = mc + sum(a * (sig_s(eps(z)) - sig_c(eps(z))) * (H / 2 - z) for z, a in barras)
        return n, m

    x = brentq(lambda x: esforcos(x)[0], 0.005, 0.25, xtol=1e-14)
    return esforcos(x)[1]


@pytest.fixture(scope="module")
def cena():
    s = secao()
    return cena_interacao(s, [("C1", 800.0, 20.0, 10.0, 34.0, 15.0), ("C2", 2500.0, 0.0, 0.0, 0.0, 0.0)],
                          n_theta=48, n_t=41)


def test_limites_e_malha_fechada(cena):
    n_max = 0.85 * FCD * (B * H - 4 * AS1) + 4 * AS1 * 210e6 * 2e-3
    n_min = -4 * AS1 * FYD
    assert cena.n_max == pytest.approx(n_max, rel=1e-9)
    assert cena.n_min == pytest.approx(n_min, rel=1e-9)
    # os polos da malha (t = 0 e t = 3) são os pontos de N uniforme, com momento nulo na seção simétrica
    assert np.allclose(cena.malha[:, 0, 0], n_min) and np.allclose(cena.malha[:, -1, 0], n_max)
    assert np.max(np.abs(cena.malha[:, [0, -1], 1:])) < 1e-6
    p1, p2 = cena.pontos
    assert p1.tem_segunda_ordem and not p2.tem_segunda_ordem
    assert not p2.ok and math.isinf(p2.aproveitamento)       # N acima do N máximo
    assert p1.aproveitamento == pytest.approx(aproveitamento_n_constante(secao(), 800.0, 34.0, 15.0), rel=1e-12)


def test_curva_mx_my_em_flexao_simples_a_mao():
    mx, my = curva_mx_my_fechada(secao(), 0.0)
    assert (mx[0], my[0]) == (mx[-1], my[-1])
    # simetria dupla: o maior Mx da curva está em My = 0 e é o MRd da flexão simples
    k = int(np.argmax(mx))
    assert abs(my[k]) < 1e-6 * mx[k]
    assert mx[k] == pytest.approx(mrd_flexao_simples(), rel=1e-6)
    assert max(-mx) == pytest.approx(mx[k], rel=1e-9)
    assert curva_mx_my_fechada(secao(), 5000.0)[0].size == 0


def test_aproveitamento_na_metade_do_resistente():
    s = secao()
    beta = math.radians(30.0)
    r = momento_resistente(s, 600.0, beta)
    u = aproveitamento_n_constante(s, 600.0, 0.5 * r.mx, 0.5 * r.my)
    assert u == pytest.approx(0.5, rel=1e-9)
    assert momento_na_direcao(r.mx, r.my, beta) == pytest.approx(math.hypot(r.mx, r.my), rel=1e-9)


def test_corte_n_m_sobre_a_superficie_e_proximo(cena):
    s = secao()
    beta = math.pi / 2                                       # plano N-Mx
    m, n = corte_n_m(cena.malha, beta)
    assert (m[0], n[0]) == (m[-1], n[-1])
    assert min(n) == pytest.approx(cena.n_min, rel=1e-9) and max(n) == pytest.approx(cena.n_max, rel=1e-9)
    pos = m > 0
    for nn in (-300.0, 0.0, 600.0, 1200.0, 1800.0):
        # m do corte em N = nn no ramo positivo (interpolação linear entre os vértices vizinhos do polígono)
        mm = None
        for k in range(len(m) - 1):
            if pos[k] and pos[k + 1] and (n[k] - nn) * (n[k + 1] - nn) <= 0.0 and n[k] != n[k + 1]:
                mm = m[k] + (nn - n[k]) / (n[k + 1] - n[k]) * (m[k + 1] - m[k])
        exato = math.hypot(*(lambda r: (r.mx, r.my))(momento_resistente(s, nn, beta)))
        assert mm is not None
        assert abs(mm - exato) <= 0.05 * exato
    # vértices do corte (um a cada seis, fora os polos) dentro da superfície
    for mk, nk in list(zip(m[:-1], n[:-1]))[::6]:
        if cena.n_min + 1.0 < nk < cena.n_max - 1.0:
            assert 0.95 <= aproveitamento_n_constante(s, nk, mk, 0.0) <= 1.0 + 1e-6


@pytest.mark.parametrize("graus", [30.0, 66.0])
def test_corte_n_m_obliquo_a_5_por_cento(cena, graus):
    """β oblíquo: a seção não é simétrica em relação ao plano do corte, e vértices podem sair um pouco da superfície
    (não convexa); vale o mesmo requisito de desenho de 5 %, para os dois lados."""
    s = secao()
    beta = math.radians(graus)
    m, n = corte_n_m(cena.malha, beta)
    for mk, nk in list(zip(m[:-1], n[:-1]))[::5]:
        if cena.n_min + 1.0 < nk < cena.n_max - 1.0 and abs(mk) > 1e-6:
            b = beta if mk > 0 else beta + math.pi
            u = aproveitamento_n_constante(s, nk, abs(mk) * math.sin(b), abs(mk) * math.cos(b))
            assert 0.95 <= u <= 1.05


def test_beta_do_ponto():
    assert beta_do_ponto(34.0, 15.0, 1.0, 1.0) == pytest.approx(math.atan2(34.0, 15.0))
    assert beta_do_ponto(0.0, 0.0, -3.0, 4.0) == pytest.approx(math.atan2(-3.0, 4.0))
    assert beta_do_ponto(0.0, 0.0) == pytest.approx(math.pi / 2)
    assert beta_do_ponto(0.0, 95.0) == 0.0


def test_secao_com_plano_dado_a_mao():
    """Plano ε = 0,001 + 0,02·y (compressão +) na 30×30: linha neutra em y = −0,05 de lado a lado; topo a 4‰
    (patamar 0,85·fcd); barra de cima a 3,2‰ (escoada, fyd); barra de baixo a −1,2‰ (−252 MPa); patamar a partir
    de y = 0,05."""
    from estructo.concreto.secao.integracao import PlanoDeformacao
    from estructo.pilares.vista import cena_secao
    c = cena_secao(secao(), PlanoDeformacao(0.001, 0.02, 0.0), n_grade=60)
    ((xa, ya), (xb, yb)), = c.linha_neutra
    assert sorted([xa, xb]) == pytest.approx([-0.15, 0.15]) and ya == pytest.approx(-0.05) == yb
    assert c.eps_c_max == pytest.approx(0.004)
    assert np.nanmax(c.sigma_c) == pytest.approx(0.85 * FCD)
    assert np.nanmin(c.sigma_c) == 0.0 and np.isnan(c.sigma_c).sum() == 0     # grade só dentro do retângulo
    cima = [b for b in c.barras if b.y > 0]
    baixo = [b for b in c.barras if b.y < 0]
    assert all(b.sigma == pytest.approx(FYD) for b in cima)
    assert all(b.eps == pytest.approx(-0.0012) and b.sigma == pytest.approx(-252e3) for b in baixo)
    assert c.eps_s_min == pytest.approx(-0.0012)
    # início do patamar (εc2 = 2‰ no C30): 0,001 + 0,02·y = 0,002 → y = 0,05 de lado a lado
    ((xa, ya), (xb, yb)), = c.linha_eps_c2
    assert sorted([xa, xb]) == pytest.approx([-0.15, 0.15]) and ya == pytest.approx(0.05) == yb


def test_secao_linha_neutra_obliqua_e_plano_elu():
    """ε = 0,0005 + 0,01·y + 0,01·x: reta x + y = −0,05, que corta x = −0,15 em y = 0,10 e y = −0,15 em x = 0,10."""
    from estructo.concreto.secao.integracao import PlanoDeformacao
    from estructo.pilares.vista import cena_secao, plano_elu
    c = cena_secao(secao(), PlanoDeformacao(0.0005, 0.01, 0.01), n_grade=20)
    ((p, q),) = c.linha_neutra
    assert [v for pt in sorted([p, q]) for v in pt] == pytest.approx([-0.15, 0.10, 0.10, -0.15])
    # plano do ELU em compressão centrada: uniforme (sem curvatura) e com a N dada
    pl = plano_elu(secao(), 1500.0, 0.0, 0.0)
    e0 = brentq(lambda e: (B * H - 4 * AS1) * sig_c(e) + 4 * AS1 * sig_s(e) - 1500.0, 0.0, 2e-3, xtol=1e-16)
    assert abs(pl.phi_x) < 1e-9 and abs(pl.phi_y) < 1e-9 and pl.e0 == pytest.approx(e0, rel=1e-7)
    assert plano_elu(secao(), 300.0, 0.0, 300.0) is None              # fora da superfície


def test_linha_neutra_tocando_vertice_do_l():
    """L (0,0)-(1,0)-(1;0,3)-(0,3;0,3)-(0,3;1)-(0;1): a reta x + y = 0,6 só toca o vértice reentrante (0,3; 0,3) e
    a parte dentro do concreto vai de (0,6; 0) a (0; 0,6), em dois trechos que se encontram no vértice."""
    from estructo.concreto.secao.integracao import PlanoDeformacao
    from estructo.pilares.vista import cena_secao
    l_ = SecaoConcreto(Concreto(30), [[(0, 0), (1, 0), (1, 0.3), (0.3, 0.3), (0.3, 1), (0, 1)]])
    c = cena_secao(l_, PlanoDeformacao(-0.006, 0.01, 0.01), n_grade=10)
    comprimento = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in c.linha_neutra)
    assert comprimento == pytest.approx(0.6 * math.sqrt(2))
