"""P.6i3d3: flexão (CEB-70) e cortante da sapata de um pilar sobre o contato rígido.

Oráculos à mão (NBR 6118:2023: 17.2.2, 17.3.5.2.1, Tabela 17.3, 19.4.1, 22.6.1; CEB-70 por Bastos, 2019, 1.6.5):
caso base reto B = L = 2,00, h = 0,50, pilar 40 × 40 centrado, cobrimento 5 cm, Ø 10 mm, C25 e CA-50, ELU com N = 1000
e peso próprio 2·2·0,5·25·1,4 = 70 kN. Pressão q = 1070/4 = 267,5 kPa, g = 70/4 = 17,5, líquida 250 kPa.
dx = 0,50 − 0,05 − 0,005 = 0,445; dy = 0,445 − 0,010 = 0,435.
"""
import math

import numpy as np
import pytest

from estructo.fundacoes.sapatas import contato as ct
from estructo.fundacoes.sapatas import flexao as fx

MAT = fx.Materiais(25.0, 500.0)
PILAR = (-0.2, 0.2, -0.2, 0.2)
FCD = 25 / 1.4 * 1000                     # kPa
FYD = 500 / 1.15 * 1000
SIGMA = 0.85 * FCD


def _reta(h=0.5, B=2.0, L=2.0):
    x = (-B / 2, B / 2, -L / 2, L / 2)
    return fx.Forma(B, L, h, h, x)


def test_flexao_cortante_centrada():
    """S1 em x = 0,20 − 0,15·0,40 = 0,14; da S1 à borda 0,86: M = 250·2·0,86²/2 = 184,9 kN·m. c = 0,80 (h/2 ≤ c ≤ 2h).
    As = M/(fyd·(d − λx/2)), λx = d − √(d² − 2M/(0,85·fcd·b)): com d = 0,445 e b = 2: 9,708 cm². As,mín = 0,15 %·2·0,5
    = 15 cm² (Tabela 17.3, C25) governa: 20 Ø10 (15,708 cm²), s = 1,89/19.
    Flexível (h = 0,50 < 2/3·0,80 = 0,533): cortante a d da face, x = 0,645: V = 250·2·(1 − 0,645) = 177,5 kN;
    VRd1 = 0,25·fctd·k·(1,2 + 40ρ1)·bw·d, fctd = 0,7·0,3·25^(2/3)/1,4, k = 1,6 − 0,445, ρ1 = 15,708/(200·44,5)."""
    forma = _reta()
    c = ct.resolver(2.0, 2.0, 1070.0, 0.0, 0.0)
    r = fx.dimensionar(forma, PILAR, c, 70.0, MAT, 0.05, 10.0)
    assert not r.rigida and r.balancos == pytest.approx((0.8, 0.8))
    sx, sy = r.secoes
    assert sx.s == pytest.approx(0.14) and sx.M == pytest.approx(250 * 2 * 0.86 ** 2 / 2)
    d = 0.445
    lx = d - math.sqrt(d * d - 2 * 184.9 / (SIGMA * 2.0))
    assert sx.armadura.As == pytest.approx(184.9 / (FYD * (d - lx / 2)), rel=1e-9)
    assert sx.armadura.As == pytest.approx(9.708e-4, rel=1e-3)
    assert sx.requerida == pytest.approx(15e-4) and sx.arranjo.n == 20
    assert sx.arranjo.s == pytest.approx(1.89 / 19) and sx.arranjo.As == pytest.approx(20 * math.pi * 0.01 ** 2 / 4)
    assert sy.d == pytest.approx(0.435)
    cx = next(k for k in r.cortes if k.eixo == "x" and k.s > 0)
    assert cx.s == pytest.approx(0.645) and cx.V == pytest.approx(177.5)
    fctd = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4
    rho = 20 * math.pi * 0.01 ** 2 / 4 / (2 * 0.445)
    assert cx.VRd1 == pytest.approx(0.25 * fctd * 1000 * (1.6 - 0.445) * (1.2 + 40 * rho) * 2 * 0.445)
    assert r.flexao_atende and r.cortante_atende


def test_momento_com_pressao_linear():
    """N = 1000 e My = 100 no pilar, peso 70: q = 1070/4 + 100·x/(2·2³/12) = 267,5 + 75x; líquida 250 + 75x. S1 do lado
    +x em 0,14: M = 2·∫(250 + 75x)(x − 0,14) dx de 0,14 a 1 = 2·(260,5·0,86²/2 + 75·0,86³/3) = 224,4686 kN·m."""
    c = ct.resolver(2.0, 2.0, 1070.0, 100.0 / 1070.0, 0.0)
    r = fx.dimensionar(_reta(), PILAR, c, 70.0, MAT, 0.05, 10.0)
    assert r.secoes[0].s == pytest.approx(0.14)
    assert r.secoes[0].M == pytest.approx(2 * (260.5 * 0.86 ** 2 / 2 + 75 * 0.86 ** 3 / 3))


def test_rigida_sem_cortante():
    """h = 0,60 ≥ 2/3·0,80 = 0,533: rígida (22.6.1); cortante numa direção não se aplica."""
    c = ct.resolver(2.0, 2.0, 1084.0, 0.0, 0.0)
    r = fx.dimensionar(_reta(h=0.6), PILAR, c, 84.0, MAT, 0.05, 10.0)
    assert r.rigida and r.cortes == () and r.cortante_atende is None


def test_balanco_fora_do_ceb70():
    """B = 3,00 com h = 0,30: c = 1,30 > 2h = 0,60: flexão não verificada pelo CEB-70."""
    forma = _reta(h=0.3, B=3.0, L=3.0)
    c = ct.resolver(3.0, 3.0, 500.0, 0.0, 0.0)
    r = fx.dimensionar(forma, PILAR, c, 0.0, MAT, 0.05, 10.0)
    assert r.flexao_atende is None and any("CEB-70" in a for a in r.avisos)


def test_peso_proporcional_a_espessura_na_chanfrada():
    """Na chanfrada a soma de g na base inteira é o peso P (g = P·t/V) e o volume da forma é o do tronco do P.6i3a:
    base 2 × 2, h0 = 0,25, h1 = 0,60, plataforma ±0,25: 1,6125 m³."""
    forma = fx.Forma(2.0, 2.0, 0.6, 0.25, (-0.25, 0.25, -0.25, 0.25))
    assert forma.volume == pytest.approx(1.6125)
    W, Wx, _Wy = fx._peso(forma, 100.0, -1.0, 1.0, -1.0, 1.0)
    assert W == pytest.approx(100.0, rel=1e-4) and Wx == pytest.approx(0.0, abs=1e-9)
    assert float(forma.espessura(0.0, 0.0)) == pytest.approx(0.6)
    assert float(forma.espessura(1.0, 0.0)) == pytest.approx(0.25)
    assert float(forma.espessura(0.625, 0.0)) == pytest.approx(0.25 + 0.35 * 0.5)


def test_secao_real_com_rampas():
    """Seção de largura 2,00: plataforma de 0,50 com t = 0,60 e rampas até 0,25 nas bordas (k = 0,75/0,35 m de largura
    por m de altura em cada lado). Para a profundidade y do bloco: A = 0,5·y + k·y² (retângulo e dois triângulos),
    momento estático em relação ao topo 0,5·y²/2 + 2·k·y³/3 (na profundidade z a rampa comprimida tem largura k·z em
    cada lado: ∫k·z·z dz = k·y³/3 por lado); σ = 0,9·0,85·fcd (a largura diminui para o topo).
    Md = σ·A·(d − zc) resolvido por bissecção aqui; As = σ·A/fyd. As,mín sobre a área real 2·0,25 + 0,35·2,5/2 = 0,9375."""
    u = np.linspace(-1.0, 1.0, 40001)
    t = np.minimum(0.6, 0.25 + 0.35 * (1.0 - np.abs(u)) / 0.75)
    d, Md, k = 0.545, 300.0, 0.75 / 0.35
    sig = 0.9 * SIGMA

    def mr(y):
        A = 0.5 * y + k * y * y
        zc = (0.5 * y * y / 2 + 2 * k * y ** 3 / 3) / A
        return sig * A * (d - zc), A

    lo, hi = 1e-6, 0.3
    for _ in range(200):
        y = (lo + hi) / 2
        lo, hi = (y, hi) if mr(y)[0] < Md else (lo, y)
    A = mr((lo + hi) / 2)[1]
    a = fx.armadura_secao_real(Md, u, t, d, MAT)
    assert a.As == pytest.approx(sig * A / FYD, rel=2e-3)
    assert a.As_min == pytest.approx(0.0015 * 0.9375, rel=1e-6)


def test_cortante_laje_numerico():
    """VRd1 com d = 0,445, bw = 2, ρ1 = 1 %: 0,25·1,28248·1000·1,155·(1,2 + 0,4)·2·0,445 = 527,4 kN; ρ1 limitado a 2 %."""
    assert fx.cortante_laje(2.0, 0.445, 0.01, MAT) == pytest.approx(0.25 * 1282.48 * 1.155 * 1.6 * 0.89, rel=1e-5)
    assert fx.cortante_laje(2.0, 0.445, 0.05, MAT) == pytest.approx(fx.cortante_laje(2.0, 0.445, 0.02, MAT))
    assert fx.cortante_laje(1.0, 0.8, 0.0, MAT) == pytest.approx(0.25 * 1282.48 * 1.0 * 1.2 * 0.8, rel=1e-5)


def test_regra_um_quinto_e_rho_min():
    """CEB-70: menor ≥ 1/5 da maior. ρmín: Tabela 17.3 com CA-50 (C35: 0,164 %); CA-60 pelo Md,mín (17.3.5.2.1):
    m = 0,8/6·1,3·fctm, fctm = 0,3·25^(2/3); λx = 0,8 − √(0,64 − 2m/σcd); ρ = m/(fyd·(0,8 − λx/2)) ≥ 0,15 %."""
    assert fx.regra_um_quinto([10.0, 1.0]) == [10.0, 2.0]
    assert fx.regra_um_quinto([None, 1.0]) == [None, 1.0]
    assert fx.Materiais(35.0, 500.0).rho_min() == pytest.approx(0.00164)
    m = 0.8 / 6 * 1.3 * 0.3 * 25 ** (2 / 3) * 1000
    lx = 0.8 - math.sqrt(0.64 - 2 * m / SIGMA)
    rho = m / (600 / 1.15 * 1000 * (0.8 - lx / 2))
    assert fx.Materiais(25.0, 600.0).rho_min() == pytest.approx(max(rho, 0.0015))


def test_forma_e_pilar_do_modelo():
    """S1 chanfrada do P.6i3a (2 × 2, h1 = 0,60, h0 = 0,25, plataforma ±0,25) e o pilar 40 × 40 no centro; com a base
    deslocada (x local de −0,2 a 1,8) o pilar fica na borda: caixa (−1,0; −0,6) e plataforma (−1,0; −0,55)."""
    from tests.test_sapata_p6i3d2 import _caso
    ed, fund, s = _caso()
    forma, pilar = fx.forma_e_pilar(ed, fund.id, s)
    assert (forma.B, forma.L, forma.h1, forma.h0) == pytest.approx((2.0, 2.0, 0.6, 0.25))
    assert forma.plataforma == pytest.approx((-0.25, 0.25, -0.25, 0.25)) and pilar == pytest.approx(PILAR)
    s.contorno = [(-0.2, -1.0), (1.8, -1.0), (1.8, 1.0), (-0.2, 1.0)]
    forma, pilar = fx.forma_e_pilar(ed, fund.id, s)
    assert pilar == pytest.approx((-1.0, -0.6, -0.2, 0.2))
    assert forma.plataforma == pytest.approx((-1.0, -0.55, -0.25, 0.25))
    assert forma.volume == pytest.approx(1.60375)       # o do centroide do P.6i3d2
