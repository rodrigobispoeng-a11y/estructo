"""U.7a — método geral (15.8.3.2): barra discretizada com M-1/r e não linearidade geométrica exata.

Oráculos independentes (soluções fechadas da viga-coluna elástica, Timoshenko e Gere, *Theory of Elastic
Stability*, 2ª ed., 1961, cap. 1):
- momentos iguais nos extremos (curvatura simples): Mmáx = M0·sec(kℓ/2), k = √(N/EI);
- momentos desiguais M_A e M_B = r·M_A: Mmáx = M_A·√(1 − 2r·cos kℓ + r²)/sen kℓ (máximo no vão);
- Euler: Ncr = π²EI/ℓ², e com imperfeição senoidal de amplitude a o momento no meio é N·a/(1 − N/Ncr).
Convergência por refinamento (erro O(h²): a razão entre erros sucessivos tende a 4) e extrapolação de Richardson.
"""
import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.pilares.metodo_geral import LeiElastica, LeiSecao, analisar_barra, carga_limite
from estructo.pilares.pilar_padrao import ForaDoDominio, acoplado_nm1r

EI, L = 1000.0, 4.0
NCR = math.pi ** 2 * EI / L ** 2


def test_momentos_iguais_secante_e_convergencia():
    n = 0.6 * NCR
    k = math.sqrt(n / EI)
    exato = 10.0 / math.cos(k * L / 2)               # 28,842
    erros = []
    for ne in (8, 16, 32):
        r = analisar_barra(LeiElastica(EI), n=n, comprimento=L, m_base=10.0, m_topo=10.0, n_elementos=ne)
        erros.append(exato - r.m_max)
        assert abs(r.x[int(abs(r.momento).argmax())] - L / 2) < 1e-12      # máximo no meio
    assert all(e > 0 for e in erros)
    for e1, e2 in zip(erros, erros[1:]):
        assert 3.5 < e1 / e2 < 4.5                       # O(h²)
    assert erros[-1] / exato < 1e-3
    m16 = exato - erros[1]
    m32 = exato - erros[2]
    assert (4 * m32 - m16) / 3 == pytest.approx(exato, rel=2e-5)   # Richardson


def test_momentos_desiguais_formula_fechada():
    r_ = 0.5
    kl = 2.5                                          # cos kℓ = −0,801 < r: máximo dentro do vão
    n = EI * (kl / L) ** 2
    ma = 20.0
    exato = ma * math.sqrt(1 - 2 * r_ * math.cos(kl) + r_ * r_) / math.sin(kl)   # ≈ 47,86
    assert exato == pytest.approx(47.86, abs=0.01)
    res = analisar_barra(LeiElastica(EI), n=n, comprimento=L, m_base=ma, m_topo=r_ * ma, n_elementos=64)
    assert res.m_max == pytest.approx(exato, rel=2e-3)
    assert res.m2_max == pytest.approx(res.m_max - (ma + (r_ * ma - ma) * res.x[int(abs(res.momento).argmax())] / L),
                                       rel=1e-12)


def test_euler_e_amplificacao_da_imperfeicao():
    a = 0.01
    n = 0.5 * NCR
    r = analisar_barra(LeiElastica(EI), n=n, comprimento=L, m_base=0.0, m_topo=0.0, imperfeicao=a, n_elementos=32)
    assert r.m_max == pytest.approx(n * a / (1 - 0.5), rel=2e-3)
    lim = carga_limite(LeiElastica(EI), n=n, comprimento=L, m_base=0.0, m_topo=0.0, imperfeicao=a, n_elementos=32)
    assert lim.fator * n == pytest.approx(NCR, rel=2e-3)
    with pytest.raises(ForaDoDominio, match="carga-limite"):
        analisar_barra(LeiElastica(EI), n=1.1 * NCR, comprimento=L, m_base=0.0, m_topo=0.0, imperfeicao=a)
    with pytest.raises(ForaDoDominio, match="compressão"):
        analisar_barra(LeiElastica(EI), n=-1.0, comprimento=L, m_base=1.0, m_topo=1.0)


def secao():
    return SecaoConcreto.retangular(Concreto(30), 0.20, 0.50,
                                    [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)])


def test_secao_armada_contra_o_pilar_padrao_acoplado():
    # Caso do U.6c: 20 × 50, Nd = 220 kN, ℓe = 12 m, momento constante 40 kN·m (αb = 1). O pilar-padrão admite a
    # flecha κ·ℓe²/10 (deformada senoidal); com M1 constante a curvatura é quase uniforme e a flecha real fica perto
    # de κ·ℓe²/8, então o pilar-padrão fica abaixo do método geral.
    s = secao()
    lei = LeiSecao(s, 220.0, math.pi / 2)
    assert lei.m_pico_pos == pytest.approx(-lei.m_pico_neg, rel=1e-9)          # seção simétrica
    geral = [analisar_barra(lei, n=220.0, comprimento=12.0, m_base=40.0, m_topo=40.0, n_elementos=ne).m_max
             for ne in (8, 16, 32)]
    assert abs(geral[2] - geral[1]) < abs(geral[1] - geral[0])                  # converge com o refinamento
    pp = acoplado_nm1r(s, nd=220.0, beta=math.pi / 2, le=12.0, lam=12.0 * math.sqrt(12) / 0.5, m1d_a=40.0,
                       alfa_b=1.0).md_tot
    assert pp < geral[2]                  # valores (45,45 contra 44,32) no PROGRESSO; tolerância só com a D-230
    with pytest.raises(ValueError, match="outro N"):
        analisar_barra(lei, n=300.0, comprimento=12.0, m_base=40.0, m_topo=40.0)
    # momento acima do pico da curva: sem equilíbrio
    with pytest.raises(ForaDoDominio):
        analisar_barra(lei, n=220.0, comprimento=12.0, m_base=1.2 * lei.m_pico_pos, m_topo=1.2 * lei.m_pico_pos)
    # momentos de sinais opostos (curvatura dupla) usam o outro lado da curva
    r = analisar_barra(lei, n=220.0, comprimento=12.0, m_base=40.0, m_topo=-40.0, n_elementos=16)
    assert r.momento[0] == pytest.approx(40.0) and r.momento[-1] == pytest.approx(-40.0)


# --- U.7c1: balanço e molas de rotação ------------------------------------------------------------------------------

def test_balanco_formula_fechada_e_euler():
    # Timoshenko e Gere, cap. 1: balanço com P axial e Q lateral no topo, k = √(P/EI):
    # δ = Q·(tg kℓ − kℓ)/(k·P) e M na base = Q·tg(kℓ)/k; Ncr = π²EI/(4ℓ²)
    from estructo.pilares.metodo_geral import APOIO_BALANCO
    lb = 3.0
    ncr = math.pi ** 2 * EI / (4 * lb * lb)
    p, q = 0.5 * ncr, 2.0
    k = math.sqrt(p / EI)
    m_base = q * math.tan(k * lb) / k                       # 10,901
    delta = q * (math.tan(k * lb) - k * lb) / (k * p)       # 0,035753
    erros = []
    for ne in (16, 32, 64):
        r = analisar_barra(LeiElastica(EI), n=p, comprimento=lb, m_base=q * lb, m_topo=0.0, n_elementos=ne,
                           apoio=APOIO_BALANCO)
        assert r.momento[0] == r.m_max
        erros.append(m_base - r.m_max)
        assert r.y[-1] == pytest.approx(delta, rel=2e-3)
    assert erros[-1] / m_base < 1e-4 and 3.5 < erros[0] / erros[1] < 4.5
    lim = carga_limite(LeiElastica(EI), n=p, comprimento=lb, m_base=0.0, m_topo=0.0, imperfeicao=0.01,
                       apoio=APOIO_BALANCO, n_elementos=64)
    assert lim.fator * p == pytest.approx(ncr, rel=1e-3)
    with pytest.raises(ValueError, match="biapoiada"):
        analisar_barra(LeiElastica(EI), n=p, comprimento=lb, m_base=1.0, m_topo=0.0, apoio=APOIO_BALANCO,
                       mola_base=1.0)


def test_molas_de_rotacao_carga_critica():
    # Barra contraventada (sem deslocamento lateral nos extremos), Timoshenko e Gere, cap. 2:
    # engaste-engaste: Ncr = 4π²EI/ℓ²; engaste-articulação: Ncr = u²EI/ℓ² com tg u = u (u = 4,4934);
    # molas iguais k nos dois extremos, modo simétrico: EI·(2u/ℓ)·cos u + k·sen u = 0, u = βℓ/2 em (π/2, π)
    from scipy.optimize import brentq
    lm = 3.0
    u_ea = brentq(lambda u: math.tan(u) - u, 4.4, 4.5)
    assert u_ea == pytest.approx(4.4934, abs=1e-4)
    km = 2000.0
    u_m = brentq(lambda u: EI * (2 * u / lm) * math.cos(u) + km * math.sin(u), math.pi / 2 + 1e-9, math.pi - 1e-9)
    casos = [(math.inf, math.inf, 4 * math.pi ** 2 * EI / lm ** 2),
             (math.inf, 0.0, u_ea ** 2 * EI / lm ** 2),
             (km, km, EI * (2 * u_m / lm) ** 2),
             (0.0, 0.0, math.pi ** 2 * EI / lm ** 2)]
    for kb, kt, ncr in casos:
        lim = carga_limite(LeiElastica(EI), n=100.0, comprimento=lm, m_base=0.0, m_topo=0.0, imperfeicao=0.001,
                           mola_base=kb, mola_topo=kt, n_elementos=64)
        assert lim.fator * 100.0 == pytest.approx(ncr, rel=2e-3)
    # momento uniforme de 1ª ordem M0 (do pórtico, já com a restrição): a mola restringe só o giro de 2ª ordem.
    # Oráculo fechado (viga-coluna elástica): w = y − yI, yI = a·x(ℓ − x), a = M0/(2EI), satisfaz
    # w'' + k²w = −k²·yI − R/EI com w(0) = w(ℓ) = 0 e w'(0) = −R/kθ (simetria: R igual nos dois extremos).
    # w = −c·cos kx + B·sen kx − a·x(ℓ − x) + c; c = −B/tg u (u = kℓ/2); R = EI(−k²c − 2a);
    # B·(k + EI·k²/(kθ·tg u)) = a·ℓ + 2a·EI/kθ (kθ → ∞: B = aℓ/k). M(0) = M0 + R; M(ℓ/2) = M0 + N·(yI + w) + R.
    n, m0 = 200.0, 10.0
    k = math.sqrt(n / EI)
    u = k * lm / 2
    a = m0 / (2 * EI)
    for kt in (math.inf, 500.0):
        flex = 0.0 if math.isinf(kt) else EI / kt
        bb = (a * lm + 2 * a * flex) / (k + flex * k * k / math.tan(u))
        c = -bb / math.tan(u)
        r_ = EI * (-k * k * c - 2 * a)
        w_meio = -c * math.cos(u) + bb * math.sin(u) - a * (lm / 2) ** 2 + c
        m_ext = m0 + r_
        m_meio = m0 + n * (a * (lm / 2) ** 2 + w_meio) + r_
        res = analisar_barra(LeiElastica(EI), n=n, comprimento=lm, m_base=m0, m_topo=m0, mola_base=kt,
                             mola_topo=kt, n_elementos=64)
        assert res.momento[0] == pytest.approx(m_ext, rel=2e-4)
        assert res.momento[-1] == pytest.approx(m_ext, rel=2e-4)
        assert res.momento[32] == pytest.approx(m_meio, rel=2e-4)
        assert res.m_max > m0                                 # a 2ª ordem aumenta o máximo
    # carga nula: o M1 fica preservado com qualquer mola (R = 0)
    res = analisar_barra(LeiElastica(EI), n=1e-9, comprimento=lm, m_base=10.0, m_topo=-4.0, mola_base=math.inf,
                         mola_topo=300.0)
    assert res.momento[0] == pytest.approx(10.0, abs=1e-6) and res.momento[-1] == pytest.approx(-4.0, abs=1e-6)
    with pytest.raises(ValueError, match="negativa"):
        analisar_barra(LeiElastica(EI), n=10.0, comprimento=lm, m_base=1.0, m_topo=1.0, mola_base=-1.0)
