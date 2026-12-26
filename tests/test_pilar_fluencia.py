"""U.7b — fluência (15.8.4) e imperfeição local (11.3.3.4.2), norma aplicada à mão no teste.

Caso: seção 20 × 50 flexionada na direção de h = 0,20 m, C30 (Eci = 5600·√30 = 30 672 MPa, 8.2.8, αE = 1),
Ic = 0,50·0,20³/12 = 3,3333·10⁻⁴ m⁴, ℓe = 6 m, lance de 3 m, φ = 2.
"""
import math

import pytest

from estructo.pilares.fluencia import (
    carga_euler_fluencia,
    excentricidade_fluencia,
    excentricidade_imperfeicao,
    theta1_local,
)
from estructo.pilares.pilar_padrao import ForaDoDominio

ECI = 5600 * math.sqrt(30) * 1000          # kPa
IC = 0.50 * 0.20 ** 3 / 12
LE = 6.0


def test_theta1_e_ea_com_os_limites():
    # H = 3: 1/(100·√3) = 0,005774 > 1/200 → 1/200; ea = 3/200/2 = 0,0075
    assert theta1_local(3.0) == pytest.approx(1 / 200)
    assert excentricidade_imperfeicao(3.0) == pytest.approx(0.0075)
    # H = 9: 1/300 exato; H = 25: 1/500 < 1/300 → 1/300
    assert theta1_local(9.0) == pytest.approx(1 / 300)
    assert theta1_local(25.0) == pytest.approx(1 / 300)
    # H = 6: 1/(100·√6) = 0,0040825, dentro da faixa
    assert theta1_local(6.0) == pytest.approx(0.0040825, abs=1e-7)
    with pytest.raises(ValueError):
        theta1_local(0.0)


def test_ecc_a_mao():
    # Ne = 10·30 672 463·3,3333·10⁻⁴/36 = 2840,04 kN
    assert carga_euler_fluencia(ECI, IC, LE) == pytest.approx(2840.04, abs=0.01)
    # Nsg = 500, Msg = 10: e = 10/500 + 0,0075 = 0,0275; expoente = 2·500/(2840,04 − 500) = 0,427343
    # 2,718^0,427343 = 1,533110; ecc = 0,0275·0,533110 = 0,014661 m
    r = excentricidade_fluencia(phi=2.0, eci=ECI, ic=IC, le=LE, ea=0.0075, nsg=500.0, msg=10.0)
    assert r.ecc == pytest.approx(0.014661, abs=2e-6)
    assert not r.hipotese_conservadora
    # Msg negativo: ea do mesmo lado, ecc negativo e de mesmo módulo
    rn = excentricidade_fluencia(phi=2.0, eci=ECI, ic=IC, le=LE, ea=0.0075, nsg=500.0, msg=-10.0)
    assert rn.ecc == pytest.approx(-r.ecc, rel=1e-12)
    # φ = 0: sem fluência
    assert excentricidade_fluencia(phi=0.0, eci=ECI, ic=IC, le=LE, ea=0.0075, nsg=500.0, msg=10.0).ecc == 0.0


def test_hipotese_conservadora_da_d229_e_recusas():
    # Nd = 1000, M1d = 30: Nsg = 714,29, Msg = 21,43, e = 0,030 + 0,0075 = 0,0375
    # expoente = 2·714,29/(2840,04 − 714,29) = 0,672029; 2,718^0,672029 = 1,958071; ecc = 0,0375·0,958071 = 0,035928
    r = excentricidade_fluencia(phi=2.0, eci=ECI, ic=IC, le=LE, ea=0.0075, nd=1000.0, m1d=30.0)
    assert r.hipotese_conservadora
    assert r.nsg == pytest.approx(714.2857, abs=1e-4)
    assert r.ecc == pytest.approx(0.035928, abs=2e-6)
    with pytest.raises(ForaDoDominio, match="Ne"):
        excentricidade_fluencia(phi=2.0, eci=ECI, ic=IC, le=LE, ea=0.0075, nsg=3000.0, msg=10.0)
    with pytest.raises(ForaDoDominio, match="compressão"):
        excentricidade_fluencia(phi=2.0, eci=ECI, ic=IC, le=LE, ea=0.0075, nsg=-1.0, msg=10.0)
    with pytest.raises(ValueError):
        excentricidade_fluencia(phi=2.0, eci=ECI, ic=IC, le=LE, ea=0.0075)
    with pytest.raises(ValueError):
        excentricidade_fluencia(phi=-1.0, eci=ECI, ic=IC, le=LE, ea=0.0075, nsg=500.0, msg=10.0)


def test_diagrama_alongado_pela_fluencia():
    # U.7b2. Oráculo por semelhança: sem barras, σf(ε) = σ0(ε/(1 + φef)); o plano (f·ε0, f·k) com f = 1 + φef dá as
    # mesmas tensões que (ε0, k) no diagrama original, logo o mesmo N e M: Mf(f·k) = M0(k) com o mesmo N.
    from dataclasses import replace

    from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
    from estructo.concreto.secao.materiais import DIAGRAMA_ELU, DIAGRAMA_SEGUNDA_ORDEM
    from estructo.concreto.secao.momento_curvatura import ponto_com_curvatura
    from estructo.pilares.metodo_geral import LeiSecao, analisar_barra

    c0 = Concreto(30, diagrama=DIAGRAMA_SEGUNDA_ORDEM)
    cf = replace(c0, fluencia=1.5)
    assert cf.eps_c2 == pytest.approx(2.5 * c0.eps_c2) and cf.eps_cu == pytest.approx(2.5 * c0.eps_cu)
    s0 = SecaoConcreto.retangular(c0, 0.20, 0.50)
    sf = SecaoConcreto.retangular(cf, 0.20, 0.50)
    for k in (0.002, 0.005):
        p0 = ponto_com_curvatura(s0, 800.0, math.pi / 2, k)
        pf = ponto_com_curvatura(sf, 800.0, math.pi / 2, 2.5 * k)
        assert pf.momento == pytest.approx(p0.momento, rel=1e-8)
        assert pf.plano.e0 == pytest.approx(2.5 * p0.plano.e0, rel=1e-8)
    with pytest.raises(ValueError, match="2ª ordem"):
        Concreto(30, diagrama=DIAGRAMA_ELU, fluencia=1.0)
    with pytest.raises(ValueError):
        Concreto(30, diagrama=DIAGRAMA_SEGUNDA_ORDEM, fluencia=-0.1)
    # no método geral, o diagrama alongado aumenta o momento de 2ª ordem
    s = SecaoConcreto.retangular(Concreto(30), 0.20, 0.50,
                                 [Barra(x, y, 16.0) for x in (-0.06, 0.06) for y in (-0.21, 0.21)])
    m = [analisar_barra(LeiSecao(s, 220.0, math.pi / 2, fluencia_ef=f), n=220.0, comprimento=12.0, m_base=40.0,
                        m_topo=40.0).m_max for f in (0.0, 0.5)]
    assert m[1] > m[0]
