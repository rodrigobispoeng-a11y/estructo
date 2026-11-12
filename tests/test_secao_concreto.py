"""U.2 — núcleo de seção de concreto (ADR-0011). Oráculos: norma aplicada à mão, soluções fechadas e integrais
numéricas independentes (D-235); nenhuma tirada de exemplo resolvido de apostila."""
import math

import numpy as np
import pytest
from scipy import integrate

from estructo.concreto.secao import (Aco, Barra, Concreto, PlanoDeformacao, SecaoConcreto, esforcos,
                                     esforcos_por_fibras)
from estructo.concreto.secao.materiais import DIAGRAMA_SEGUNDA_ORDEM, PERFIL_2014


# --- materiais: NBR 6118:2023, 8.2.10.1, contas à mão -----------------------------------------------------
def test_parametros_c30():
    c = Concreto(30.0)
    assert (c.eps_c2, c.eps_cu, c.n, c.eta_c) == (2.0e-3, 3.5e-3, 2.0, 1.0)
    assert c.fcd == pytest.approx(30_000 / 1.4)
    assert c.sigma_pico == pytest.approx(0.85 * 30_000 / 1.4)


def test_parametros_c70():
    c = Concreto(70.0)
    # εc2 = 2,0 ‰ + 0,085 ‰·20^0,53 ; 20^0,53 = e^(0,53·ln 20) = e^1,58773 = 4,8925
    assert c.eps_c2 == pytest.approx(2.0e-3 + 0.085e-3 * 4.8925, rel=1e-4)
    # εcu = 2,6 ‰ + 35 ‰·(0,2)^4 = 2,6 + 0,056 = 2,656 ‰
    assert c.eps_cu == pytest.approx(2.656e-3)
    # n = 1,4 + 23,4·0,2^4 = 1,43744
    assert c.n == pytest.approx(1.43744)
    # ηc = (40/70)^(1/3) = 0,82982
    assert c.eta_c == pytest.approx(0.82982, rel=1e-4)


def test_parametros_c90_e_perfil_2014():
    c = Concreto(90.0)
    assert c.eps_cu == pytest.approx(2.6e-3)
    assert c.n == pytest.approx(1.4)
    assert Concreto(90.0, norma=PERFIL_2014).eta_c == 1.0      # a 2014 não tem ηc
    with pytest.raises(ValueError):
        Concreto(15.0)


def test_diagrama_de_segunda_ordem_tem_pico_1_10():
    assert Concreto(30, diagrama=DIAGRAMA_SEGUNDA_ORDEM).sigma_pico == pytest.approx(1.10 * Concreto(30).sigma_pico)


def test_aco_bilinear():
    a = Aco(500.0)
    assert a.fyd == pytest.approx(500_000 / 1.15)
    assert a.eps_yd == pytest.approx(500 / 1.15 / 210_000)
    assert float(a.tensao(-0.01)) == pytest.approx(-a.fyd)
    assert float(a.tensao(0.001)) == pytest.approx(210_000.0)


# --- geometria ----------------------------------------------------------------------------------------------
def test_propriedades_retangulo_e_l():
    s = SecaoConcreto.retangular(Concreto(25), 0.2, 0.5)
    A, Sx, Sy, Ixx, Iyy, Ixy = s.momentos_de_area()
    assert A == pytest.approx(0.1)
    assert Ixx == pytest.approx(0.2 * 0.5 ** 3 / 12)
    assert Iyy == pytest.approx(0.5 * 0.2 ** 3 / 12)
    assert (Sx, Sy, Ixy) == pytest.approx((0, 0, 0), abs=1e-15)
    # L: 0,6×0,2 (aba horizontal) + 0,2×0,4 (aba vertical acima, à esquerda); área 0,2; centroide à mão:
    # x = (0,12·0,3 + 0,08·0,1)/0,2 = 0,22 ; y = (0,12·0,1 + 0,08·0,4)/0,2 = 0,22
    L = SecaoConcreto(Concreto(25), [[(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]])
    assert L.area == pytest.approx(0.2)
    assert L.centroide == pytest.approx((0.22, 0.22))


def test_contorno_horario_e_reorientado():
    s = SecaoConcreto(Concreto(25), [[(0, 0), (0, 1), (1, 1), (1, 0)]], furos=[[(0.25, 0.25), (0.75, 0.25),
                                                                                (0.75, 0.75), (0.25, 0.75)]])
    assert s.area == pytest.approx(0.75)


# --- integração: soluções fechadas ---------------------------------------------------------------------
def test_compressao_uniforme_com_barras():
    c = Concreto(30)
    barras = [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)]
    s = SecaoConcreto.retangular(c, 0.2, 0.5, barras)
    r = esforcos(s, PlanoDeformacao(2.5e-3))
    as_ = 4 * math.pi * 0.016 ** 2 / 4
    esperado = c.sigma_pico * 0.1 + as_ * (Aco().fyd - c.sigma_pico)    # barra desconta o concreto
    assert r.n == pytest.approx(esperado)
    assert (r.mx, r.my) == pytest.approx((0, 0), abs=1e-9)


def test_bloco_parabola_retangulo_17_21_e_99_238():
    """ε na borda = εcu = 3,5 ‰ e linha neutra a x da borda: Rc = (17/21)·σpico·b·x, com o ponto de aplicação a
    (99/238)·x da borda (integral fechada do diagrama parábola-retângulo com εc2/εcu = 4/7)."""
    c = Concreto(30)
    b, h, x = 0.2, 0.5, 0.3
    phi = c.eps_cu / x
    plano = PlanoDeformacao(e0=c.eps_cu - phi * h / 2, phi_x=phi)
    r = esforcos(SecaoConcreto.retangular(c, b, h), plano)
    rc = 17 / 21 * c.sigma_pico * b * x
    assert r.n == pytest.approx(rc, rel=1e-12)
    assert r.mx == pytest.approx(rc * (h / 2 - 99 / 238 * x), rel=1e-12)
    assert r.my == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize("fck", [55, 70, 90])
def test_expoente_fracionario_contra_quad(fck):
    """Retângulo b×h com ε de 0 (fibra inferior) a 1,3·εc2 (superior): integral numérica independente."""
    c = Concreto(fck)
    b, h = 0.25, 0.6
    e_top = 1.3 * c.eps_c2
    phi = e_top / h
    plano = PlanoDeformacao(e0=e_top / 2, phi_x=phi)
    r = esforcos(SecaoConcreto.retangular(c, b, h), plano)
    sig = lambda y: float(c.tensao(e_top / 2 + phi * y))
    n_ref = b * integrate.quad(sig, -h / 2, h / 2, points=[(c.eps_c2 - e_top / 2) / phi], epsabs=1e-12)[0]
    m_ref = b * integrate.quad(lambda y: sig(y) * y, -h / 2, h / 2, points=[(c.eps_c2 - e_top / 2) / phi],
                               epsabs=1e-12)[0]
    assert r.n == pytest.approx(n_ref, rel=2e-6)
    assert r.mx == pytest.approx(m_ref, rel=2e-6)


def test_so_aco_tracionado():
    barras = [Barra(0.0, 0.0, 20.0), Barra(0.1, 0.0, 20.0)]
    s = SecaoConcreto.retangular(Concreto(25), 0.3, 0.3, barras)
    r = esforcos(s, PlanoDeformacao(-0.01))
    assert r.n == pytest.approx(-2 * math.pi * 0.01 ** 2 * Aco().fyd)
    assert r.my == pytest.approx(-math.pi * 0.01 ** 2 * Aco().fyd * 0.1)


# --- integração: conferências cruzadas -----------------------------------------------------------------
PLANOS = [PlanoDeformacao(1e-3, 6e-3, 2e-3), PlanoDeformacao(-0.5e-3, 9e-3, -7e-3),
          PlanoDeformacao(2.2e-3, 1e-3, 0.5e-3)]


@pytest.mark.parametrize("plano", PLANOS)
@pytest.mark.parametrize("fck", [30, 75])
def test_l_e_caixao_contra_fibras(plano, fck):
    c = Concreto(fck)
    L = SecaoConcreto(c, [[(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]],
                      barras=[Barra(0.05, 0.05, 20.0), Barra(0.55, 0.05, 20.0), Barra(0.05, 0.55, 20.0)])
    caixa = SecaoConcreto(c, [[(-0.5, -0.4), (0.5, -0.4), (0.5, 0.4), (-0.5, 0.4)]],
                          furos=[[(-0.35, -0.25), (0.35, -0.25), (0.35, 0.25), (-0.35, 0.25)]])
    for s in (L, caixa):
        a = esforcos(s, plano)
        f = esforcos_por_fibras(s, plano, lado=0.0025)
        escala = abs(a.n) + 1.0
        assert a.n == pytest.approx(f.n, abs=1e-5 * escala)
        assert a.mx == pytest.approx(f.mx, abs=1e-5 * escala)
        assert a.my == pytest.approx(f.my, abs=1e-5 * escala)


def test_fibras_convergem():
    c = Concreto(30)
    s = SecaoConcreto(c, [[(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]])
    p = PlanoDeformacao(1e-3, 6e-3, 2e-3)
    a = esforcos(s, p).n
    erros = [abs(esforcos_por_fibras(s, p, lado=h).n - a) for h in (0.02, 0.01, 0.005)]
    assert erros[2] < erros[1] < erros[0]


def test_furo_e_diferenca_de_secoes():
    c = Concreto(40)
    p = PlanoDeformacao(0.8e-3, 5e-3, -3e-3)
    fora = [(-0.5, -0.4), (0.5, -0.4), (0.5, 0.4), (-0.5, 0.4)]
    dentro = [(-0.2, -0.1), (0.3, -0.1), (0.3, 0.25), (-0.2, 0.25)]
    a = esforcos(SecaoConcreto(c, [fora], [dentro]), p)
    b = esforcos(SecaoConcreto(c, [fora]), p)
    d = esforcos(SecaoConcreto(c, [dentro]), p)
    assert (a.n, a.mx, a.my) == pytest.approx((b.n - d.n, b.mx - d.mx, b.my - d.my))


@pytest.mark.parametrize("theta", [0.3, 1.2, 2.5])
def test_invariancia_por_rotacao(theta):
    c = Concreto(35)
    pol = np.array([(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)])
    barras = [(0.05, 0.05), (0.55, 0.05), (0.05, 0.55)]
    R = np.array([[math.cos(theta), -math.sin(theta)], [math.sin(theta), math.cos(theta)]])
    p = PlanoDeformacao(1e-3, 6e-3, 2e-3)
    a = esforcos(SecaoConcreto(c, [pol], barras=[Barra(x, y, 20.0) for x, y in barras]), p)
    # gradiente (φy, φx) gira junto com a seção
    gx, gy = R @ np.array([p.phi_y, p.phi_x])
    rb = [R @ np.array(q) for q in barras]
    b = esforcos(SecaoConcreto(c, [pol @ R.T], barras=[Barra(q[0], q[1], 20.0) for q in rb]),
                 PlanoDeformacao(p.e0, phi_x=gy, phi_y=gx))
    assert b.n == pytest.approx(a.n)
    # o vetor (My, Mx) = ∫σ·(x, y) gira com R
    assert np.array([b.my, b.mx]) == pytest.approx(R @ np.array([a.my, a.mx]))


@pytest.mark.parametrize("fck", [30, 80])
def test_tangente_igual_a_diferenca_finita(fck):
    c = Concreto(fck)
    s = SecaoConcreto.retangular(c, 0.3, 0.7, [Barra(x, y, 20.0) for x in (-0.1, 0.1) for y in (-0.3, 0.3)])
    p = PlanoDeformacao(0.7e-3, 3e-3, 1e-3)
    K = esforcos(s, p).tangente
    h = 1e-8
    for j, campo in enumerate(("e0", "phi_x", "phi_y")):
        d = {k: getattr(p, k) for k in ("e0", "phi_x", "phi_y")}
        d[campo] += h
        mais = esforcos(s, PlanoDeformacao(**d))
        d[campo] -= 2 * h
        menos = esforcos(s, PlanoDeformacao(**d))
        col = np.array([mais.n - menos.n, mais.mx - menos.mx, mais.my - menos.my]) / (2 * h)
        assert K[:, j] == pytest.approx(col, rel=1e-5, abs=1e-3)


def test_circular_area_e_compressao():
    c = Concreto(30)
    s = SecaoConcreto.circular(c, 0.5)
    assert s.area == pytest.approx(math.pi * 0.25 ** 2, rel=1e-12)
    assert esforcos(s, PlanoDeformacao(3e-3)).n == pytest.approx(c.sigma_pico * math.pi * 0.0625, rel=1e-12)


@pytest.mark.parametrize("fck, rel", [(30, 1e-5), (80, 5e-4)])
def test_tangente_com_zona_plastificada_e_barra_escoada(fck, rel):
    """Plano que passa de εc2 no concreto e escoa barras (εyd = 2,07‰): exercita as quebras da integração.
    Com n fracionário (C80) a tolerância é a do erro declarado da tangente (docstring de integracao)."""
    c = Concreto(fck)
    s = SecaoConcreto.retangular(c, 0.3, 0.7, [Barra(x, y, 20.0) for x in (-0.1, 0.1) for y in (-0.3, 0.3)])
    p = PlanoDeformacao(0.5e-3, 9e-3, 1e-3)          # topo: 0,5 + 3,15 + 0,15 = 3,8‰ > εc2; barra de baixo −2,3‰
    assert p.em(0.1, 0.3) > c.quebras()[1]
    assert p.em(-0.1, -0.3) < -(500 / 1.15) / 210000          # εyd = fyd/Es = 2,070‰ (MPa/MPa)
    K = esforcos(s, p).tangente
    h = 1e-8
    for j, campo in enumerate(("e0", "phi_x", "phi_y")):
        d = {k: getattr(p, k) for k in ("e0", "phi_x", "phi_y")}
        d[campo] += h
        mais = esforcos(s, PlanoDeformacao(**d))
        d[campo] -= 2 * h
        menos = esforcos(s, PlanoDeformacao(**d))
        col = np.array([mais.n - menos.n, mais.mx - menos.mx, mais.my - menos.my]) / (2 * h)
        assert K[:, j] == pytest.approx(col, rel=rel, abs=1e-2)


def test_bitola_em_mm_e_conversao_unica():
    """ADR-0001: bitola em mm, área em m² pela conversão única mm→m."""
    from estructo.unidades import m_para_mm, mm_para_m
    assert mm_para_m(20.0) == pytest.approx(0.020)
    assert m_para_mm(mm_para_m(12.5)) == pytest.approx(12.5)
    assert Barra(0.0, 0.0, 20.0).area == pytest.approx(math.pi * 0.01 ** 2)      # 3,1416 cm²
    with pytest.raises(ValueError):
        Barra(0.0, 0.0, 0.020)                                                  # bitola passada em m
