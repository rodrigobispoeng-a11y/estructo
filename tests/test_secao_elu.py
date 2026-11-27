"""U.3 — ELU e equilíbrio da seção (ADR-0011, proposta 3.3).

Oráculos (D-235): conta à mão escrita no teste, com o bloco parábola-retângulo fechado (resultante 17/21 de
0,85·fcd·b·x, braço 99/238·x a partir da borda, até C50) e equilíbrio escalar resolvido aqui, sem o integrador
por Green nem os pivôs do código; simetria e definições exatas do aproveitamento.
"""
import math

import pytest
from scipy.optimize import brentq

from estructo.concreto.secao import Barra, Concreto, PlanoDeformacao, SecaoConcreto, esforcos
from estructo.concreto.secao.elu import (aproveitamento_n_constante, dentro_da_superficie, aproveitamento_radial, curva_mx_my, curva_n_m,
                                         dominio, limites_normal, momento_resistente, plano_de_ruina,
                                         superficie_interacao)
from estructo.concreto.secao.equilibrio import equilibrio

# Retângulo 20 × 50 cm, C30, CA-50, 4 ø16 com o centro a 4 cm das faces maiores (y = ±0,21 m).
B, H, YB = 0.20, 0.50, 0.21
FCD = 30_000 / 1.4                      # kPa
SCD = 0.85 * FCD                        # 18 214,3 kPa
FYD = 500_000 / 1.15                    # 434 782,6 kPa
ES = 210_000_000.0                      # kPa
A16 = math.pi * 0.008 ** 2              # 2,0106 cm²
AS_CAMADA = 2 * A16


def secao(fck=30):
    return SecaoConcreto.retangular(Concreto(fck), B, H, [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-YB, YB)])


def sigma_aco(e):
    return max(-FYD, min(FYD, ES * e))


def sigma_conc(e):                      # parábola-retângulo até C50 (n = 2, εc2 = 2‰)
    if e <= 0:
        return 0.0
    t = min(e / 2e-3, 1.0)
    return SCD * (1 - (1 - t) ** 2)


def test_limites_de_n_a_mao():
    n_min, n_max = limites_normal(secao())
    assert n_min == pytest.approx(-4 * A16 * FYD, rel=1e-12)                       # tração uniforme 10‰
    # compressão uniforme 2‰: concreto líquido + aço a Es·2‰ = 420 MPa (abaixo de fyd)
    assert n_max == pytest.approx(SCD * (B * H - 4 * A16) + 4 * A16 * ES * 2e-3, rel=1e-12)


def bloco(et, x):
    """Resultante e distância à borda comprimida do bloco parábola-retângulo (n = 2, εc2 = 2‰) com a borda a εt e
    linha neutra a x. Com ρ = εc2/εt e u = ε/εt: ∫f du = 1 − ρ/3 e ∫f·u du = 1/2 − ρ²/12 (εt ≥ εc2), ou
    1/ρ − 1/(3ρ²) e 2/(3ρ) − 1/(4ρ²) (εt < εc2). Em εt = 3,5‰ dá 17/21 e 99/238."""
    r = 2e-3 / et
    if et >= 2e-3:
        a0, a1 = 1 - r / 3, 0.5 - r * r / 12
    else:
        a0, a1 = 1 / r - 1 / (3 * r * r), 2 / (3 * r) - 1 / (4 * r * r)
    return SCD * B * x * a0, x * (1 - a1 / a0)


@pytest.mark.parametrize("n, dom", [(0.0, "2"), (600.0, "3"), (1300.0, "4")])
def test_flexao_composta_reta_a_mao(n, dom):
    """Compressão do lado +y (θ = 90°). Linha neutra x pelo equilíbrio escalar: bloco de concreto fechado, aço
    comprimido a d' = 4 cm descontando o concreto, aço tracionado a d = 46 cm; pivô A ou B conforme x."""
    d, d1 = H / 2 + YB, H / 2 - YB
    x23 = d * 3.5 / 13.5

    def deformacoes(x):
        et = 3.5e-3 if x >= x23 else 10e-3 * x / (d - x)
        k = et / x
        return et, et - k * d1, et - k * d          # topo, aço comprimido, aço tracionado

    def forca(x):
        et, e1, e2 = deformacoes(x)
        cc, _ = bloco(et, x)
        return cc + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1)) + AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2)) - n

    x = brentq(forca, 0.01, H, xtol=1e-14)
    et, e1, e2 = deformacoes(x)
    cc, a = bloco(et, x)
    m = (cc * (H / 2 - a)                                        # momentos em relação ao centro (y = 0)
         + AS_CAMADA * (sigma_aco(e1) - sigma_conc(e1)) * YB
         - AS_CAMADA * (sigma_aco(e2) - sigma_conc(e2)) * YB)
    r = momento_resistente(secao(), n, math.pi / 2)
    assert r.dominio == dom
    assert r.n == pytest.approx(n, abs=1e-6)
    assert r.mx == pytest.approx(m, rel=1e-9)
    assert r.my == pytest.approx(0.0, abs=1e-9)
    p = plano_de_ruina(secao(), r.theta, r.t)                    # linha neutra igual à da conta à mão
    assert -p.e0 / p.phi_x == pytest.approx(H / 2 - x, rel=1e-9)


def test_pivos_continuos_e_dominios():
    s = secao()
    th = math.pi / 2
    for t in (1.0, 2.0):
        a = plano_de_ruina(s, th, t - 1e-12)
        b = plano_de_ruina(s, th, t + 1e-12)
        assert a.e0 == pytest.approx(b.e0, abs=1e-12) and a.phi_x == pytest.approx(b.phi_x, abs=1e-10)
    # x/d à mão: domínio 3 se 0,259·d ≤ x ≤ x34 = d·εcu/(εcu + εyd); 4 até d; 4a até h; 5 depois
    d = H / 2 + YB
    eyd = FYD / ES
    x34 = d * 3.5e-3 / (3.5e-3 + eyd)
    for t in (0.2, 0.9, 1.1, 1.4, 1.6, 1.8, 1.95, 2.0, 2.5, 3.0):
        p = plano_de_ruina(s, th, t)
        e_topo = p.e0 + p.phi_x * H / 2
        e_aco = p.e0 - p.phi_x * YB
        if t <= 1:
            esperado = "1" if e_topo <= 0 else "2"
            assert e_aco == pytest.approx(-10e-3)
        elif t <= 2:
            assert e_topo == pytest.approx(3.5e-3)
            x = H / 2 - (-p.e0 / p.phi_x)
            esperado = "3" if x <= x34 else ("4" if x < d else "4a")
        else:
            esperado = "5"
            # pivô C: ε = 2‰ a 3/7·h da borda comprimida
            assert p.e0 + p.phi_x * (H / 2 - 3 / 7 * H) == pytest.approx(2e-3)
        assert dominio(s, th, t) == esperado


def test_simetria_mx_my_no_quadrado():
    c = Concreto(40)
    q = SecaoConcreto.retangular(c, 0.4, 0.4, [Barra(x, y, 20.0) for x in (-0.15, 0.15) for y in (-0.15, 0.15)])
    a = momento_resistente(q, 1500.0, 0.0)              # momento na direção +My
    b = momento_resistente(q, 1500.0, math.pi / 2)      # direção +Mx
    assert a.my == pytest.approx(b.mx, rel=1e-9)
    assert a.mx == pytest.approx(0.0, abs=1e-6) and b.my == pytest.approx(0.0, abs=1e-6)
    # oblíqua a 45°: componentes iguais
    c45 = momento_resistente(q, 1500.0, math.pi / 4)
    assert c45.mx == pytest.approx(c45.my, rel=1e-9)
    assert math.hypot(c45.mx, c45.my) < a.my * math.sqrt(2)     # curva convexa abaixo do quadrado circunscrito


def test_curvas_e_superficie_consistentes():
    s = secao()
    n_min, n_max = limites_normal(s)
    pts = curva_mx_my(s, 600.0, n_theta=24)
    assert len(pts) == 24
    assert all(p.n == pytest.approx(600.0, abs=1e-6) for p in pts)
    nm = curva_n_m(s, math.pi / 2, n_pontos=9)
    assert [p.n for p in nm] == sorted(p.n for p in nm)
    assert all(n_min < p.n < n_max and p.mx > 0 for p in nm)
    sup = superficie_interacao(s, n_theta=8, n_t=7)
    assert sup.shape == (8, 7, 3)
    assert sup[:, -1, 0] == pytest.approx([n_max] * 8)
    assert sup[:, 0, 0] == pytest.approx([n_min] * 8)
    assert curva_mx_my(s, n_max * 1.01) == []


def test_aproveitamento_definicoes_exatas():
    s = secao()
    r = momento_resistente(s, 600.0, math.radians(30))
    assert aproveitamento_n_constante(s, 600.0, r.mx, r.my) == pytest.approx(1.0, rel=1e-9)
    assert aproveitamento_n_constante(s, 600.0, 0.4 * r.mx, 0.4 * r.my) == pytest.approx(0.4, rel=1e-9)
    # raio da origem: o ponto da superfície escalado por 0,5 tem aproveitamento 0,5 por definição
    assert aproveitamento_radial(s, 300.0, 0.5 * r.mx, 0.5 * r.my) == pytest.approx(0.5, rel=1e-7)
    # raio de um ponto de 1ª ordem: o meio do caminho até a superfície também dá 0,5
    o = (600.0, 0.0, 0.0)
    assert aproveitamento_radial(s, 600.0, 0.5 * r.mx, 0.5 * r.my, origem=o) == pytest.approx(0.5, rel=1e-7)
    assert aproveitamento_n_constante(s, 1e6, 0.0, 0.0) == math.inf


@pytest.mark.parametrize("fck", [30, 70])
def test_equilibrio_volta_ao_plano(fck):
    s = secao(fck)
    p = PlanoDeformacao(0.6e-3, 4e-3, -2e-3)
    r = esforcos(s, p)
    e = equilibrio(s, r.n, r.mx, r.my)
    assert e.convergiu
    assert (e.plano.e0, e.plano.phi_x, e.plano.phi_y) == pytest.approx((p.e0, p.phi_x, p.phi_y), rel=1e-7)


def test_equilibrio_fora_da_capacidade_nao_converge():
    s = secao()
    _, n_max = limites_normal(s)
    e = equilibrio(s, 1.5 * n_max, 0.0, 0.0)
    assert not e.convergiu


def _assimetrica():
    """Retângulo 20 × 50, C30, 4 ø25 só junto da face +y: em N alto a curva Mx-My não envolve M = 0."""
    return SecaoConcreto.retangular(Concreto(30), B, H, [Barra(x, YB, 25.0) for x in (-0.06, -0.02, 0.02, 0.06)])


def test_radial_em_secao_assimetrica():
    s = _assimetrica()
    n = 2532.0
    pts = curva_mx_my(s, n, n_theta=36)
    mxs = [p.mx for p in pts]
    assert min(mxs) > 0.0                                        # M = 0 fora da curva neste N
    assert aproveitamento_n_constante(s, n, 0.0, 0.0) == math.inf
    meio = 0.5 * (min(mxs) + max(mxs))
    assert dentro_da_superficie(s, n, meio, 0.0)                  # dentro pela convexidade da curva
    assert not dentro_da_superficie(s, n, 1.05 * max(mxs), 0.0)
    # um ponto da curva tem aproveitamento radial 1 de qualquer origem interna (definição)
    p = pts[5]
    assert aproveitamento_radial(s, p.n, p.mx, p.my) == pytest.approx(1.0, rel=1e-7)
    o = (2400.0, meio * 2400 / n, 0.0)
    assert dentro_da_superficie(s, *o)
    assert aproveitamento_radial(s, p.n, p.mx, p.my, origem=o) == pytest.approx(1.0, rel=1e-7)
    # o meio do caminho da origem interna até o ponto da curva tem 0,5
    q = [0.5 * (a + b) for a, b in zip(o, (p.n, p.mx, p.my))]
    assert aproveitamento_radial(s, *q, origem=o) == pytest.approx(0.5, rel=1e-6)
    # e um ponto interno qualquer, com a origem dos esforços, fica abaixo de 1
    assert aproveitamento_radial(s, n, meio, 0.0) < 1.0


@pytest.mark.parametrize("n", [-300.0, 0.0, 1300.0])
@pytest.mark.parametrize("beta", [0.3, 1.2, 2.5])
def test_equilibrio_perto_da_superficie_e_em_flexo_tracao(n, beta):
    """Pontos a 0,9 e 0,999 do resistente: o plano achado reproduz os esforços (flexo-tração com aço escoado e
    concreto quase todo tracionado tem tangente singular no caminho)."""
    s = secao()
    r = momento_resistente(s, n, beta)
    for f in (0.9, 0.999):
        e = equilibrio(s, n, f * r.mx, f * r.my)
        assert e.convergiu
        q = esforcos(s, e.plano)
        assert (q.n, q.mx, q.my) == pytest.approx((n, f * r.mx, f * r.my), abs=1e-6)


def test_tracao_pura_dominio_1_a_mao():
    """t = 0: tração uniforme de 10‰, todas as barras em −fyd, concreto sem tensão; domínio 1."""
    s = secao()
    p = plano_de_ruina(s, 0.7, 0.0)
    assert (p.e0, p.phi_x, p.phi_y) == pytest.approx((-10e-3, 0.0, 0.0), abs=1e-15)
    r = esforcos(s, p)
    assert (r.n, r.mx, r.my) == pytest.approx((-4 * A16 * FYD, 0.0, 0.0), abs=1e-9)
    assert dominio(s, 0.7, 0.0) == "1"


def test_resultantes_sem_tangente_a_mao_e_iguais_a_esforcos():
    """`resultantes` (N, Mx, My sem a tangente, usado pelo ELU por desempenho). Oráculo à mão: compressão uniforme
    2‰ dá N = σcd·(b·h − As) + As·Es·2‰ e momentos nulos (seção duplamente simétrica). Nos planos inclinados, os
    mesmos N, Mx e My de `esforcos` (mesmas contas, só sem a tangente)."""
    from estructo.concreto.secao.integracao import resultantes
    s = secao()
    n, mx, my = resultantes(s, PlanoDeformacao(2e-3))
    assert n == pytest.approx(SCD * (B * H - 4 * A16) + 4 * A16 * ES * 2e-3, rel=1e-12)
    assert abs(mx) < 1e-9 and abs(my) < 1e-9
    for p in (PlanoDeformacao(0.6e-3, 4e-3, -2e-3), PlanoDeformacao(-1e-3, 12e-3, 0.0), PlanoDeformacao(1e-3, -3e-3, 9e-3)):
        r, e = resultantes(s, p), esforcos(s, p)
        assert r == pytest.approx((e.n, e.mx, e.my), rel=1e-12, abs=1e-9)
    # C70 (n fracionário) com CA-50 e CA-60 juntos e sem descontar o concreto nas barras: só a ordem das somas muda
    from estructo.concreto.secao.materiais import Aco
    s2 = SecaoConcreto.retangular(Concreto(70), B, H, [Barra(x, y, 16.0, aco=Aco(fyk=500.0 if y < 0 else 600.0))
                                                       for x in (-0.06, 0.06) for y in (-YB, YB)])
    s2.descontar_concreto_nas_barras = False
    for p in (PlanoDeformacao(0.6e-3, 4e-3, -2e-3), PlanoDeformacao(1e-3, -3e-3, 9e-3)):
        r, e = resultantes(s2, p), esforcos(s2, p)
        assert r == pytest.approx((e.n, e.mx, e.my), rel=1e-12, abs=1e-9)
