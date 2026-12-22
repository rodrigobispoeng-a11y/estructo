"""V.4 (D-281): testes de ELS trazidos do VigaCalc (`tests/test_els.py` do FNSvigas, sem mudar oráculo nem
tolerância; os que passam pelo `viga.py` do app vêm com o V.5). Estados-limites de serviço (els.py e viga.calcular_els), conferidos com a apostila de vigas do
Bastos (UNESP, NBR 6118:2023): flecha do exemplo 16.12, fissuração da viga longarina do
exemplo 17.1 (seção T) e da seção sobre o pilar P2 da viga VS1 (item 19.9)."""

import math

import pytest

from estructo.vigas import els
from estructo.vigas import flexao as fx

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")

ES = 21_000.0                  # kN/cm²


def test_modulo_de_elasticidade():
    m = els.modulo(20.0, "basalto")                 # Bastos 16.12
    assert m.eci == pytest.approx(30_053, rel=1e-4)
    assert m.alpha_i == pytest.approx(0.85)
    assert m.ecs == pytest.approx(25_545, rel=1e-4)
    m = els.modulo(30.0, "basalto")                 # Bastos 19.9: Ecs = 3.221 kN/cm²
    assert m.ecs / 10 == pytest.approx(3221, rel=1e-3)
    m = els.modulo(60.0, "granito")                 # 8.2.8, fck > 50 MPa
    assert m.eci == pytest.approx(21.5e3 * (6.0 + 1.25) ** (1 / 3))
    assert m.alpha_i == pytest.approx(0.95)


def test_coeficiente_xi_da_tabela_17_1():
    for t, valor in ((0.5, 0.54), (1, 0.68), (2, 0.84), (3, 0.95), (5, 1.12), (10, 1.36),
                     (20, 1.64), (40, 1.89), (70, 2.00)):
        assert els.xi(t) == pytest.approx(valor, abs=0.006), t
    assert els.xi(100) == 2.0


def test_flecha_do_exemplo_16_12():
    """C20 com basalto, 20 × 80, d = 77, 4 Ø20, g = q = 10 kN/m, ℓ = 10 m, t0 = 1 mês."""
    sec = fx.secao(20.0, 80.0)
    conc = fx.concreto(20.0)
    mod = els.modulo(20.0, "basalto")
    assert els.momento_fissuracao(sec, True, conc.fctm) == pytest.approx(7072, rel=1e-3)
    arm = els.Armadura(12.60, 77.0, 0.0, 0.0, 20.0, 3.5)
    f = els.flecha(sec, True, arm, 16_250.0, conc, mod, ES, "biapoiado", 1000.0, 1.0, 250)
    assert f.fissurada
    assert f.e2.ae == pytest.approx(8.22, abs=0.005)
    # a raiz de x² + 10,358·x − 797,5 = 0 é 23,53 cm (a apostila escreve 22,58); III quase não
    # muda, porque o momento estático é nulo na raiz: 382.996 contra 383.483 cm⁴
    assert f.e2.x == pytest.approx(23.53, abs=0.01)
    assert f.e2.i == pytest.approx(383_483, rel=2e-3)
    assert f.ei_eq == pytest.approx(1_078_538_307, rel=2e-3)
    assert f.ai == pytest.approx(1.57, abs=0.005)
    assert f.alpha_f == pytest.approx(1.32, abs=0.005)
    assert f.at == pytest.approx(3.64, abs=0.01)
    assert f.lim == pytest.approx(4.00) and f.ok
    lo, hi = f.contraflecha
    assert lo == f.ai and hi == pytest.approx(f.ai * (1 + f.alpha_f / 2))
    # suporte de parede: ℓ/500 = 2,0 cm, limitado a 10 mm
    f = els.flecha(sec, True, arm, 16_250.0, conc, mod, ES, "biapoiado", 1000.0, 1.0, 500)
    assert f.lim == pytest.approx(1.0) and not f.ok


def test_fissuracao_da_secao_t_do_exemplo_17_1():
    """Longarina: bf = 325, hf = 20, bw = 25, h = 200, 28 Ø25 em d = 186,5 e 8 Ø16 em d′ = 5."""
    sec = fx.secao(25.0, 200.0, 325.0, 20.0)
    e2 = els.estadio2(sec, True, 6.56, 137.20, 186.5, 16.00, 5.0)
    assert e2.x == pytest.approx(30.90, abs=0.01)
    assert e2.i == pytest.approx(24_928_131, rel=1e-3)
    sigma = 547_750 / e2.i * (186.5 - e2.x) * 6.56
    assert sigma == pytest.approx(22.43, abs=0.01)
    wk1, wk2 = els.aberturas(25.0, 2.25, 25.18, ES, 0.07264, 3.51)
    assert wk1 == pytest.approx(0.11, abs=0.005)
    assert wk2 == pytest.approx(0.23, abs=0.005)
    assert els.aberturas(25.0, 2.25, sigma, ES, 0.07264, 3.51)[0] == pytest.approx(0.10,
                                                                                   abs=0.005)


def test_fissuracao_sobre_o_pilar_da_viga_vs1():
    """19 × 60, C30, M = −9.911 kN·cm (frequente), 6 Ø12,5 em d = 55, 2 Ø12,5 em d′ = 3."""
    sec = fx.secao(19.0, 60.0)
    conc = fx.concreto(30.0)
    arm = els.Armadura(7.50, 55.0, 2.50, 3.0, 12.5, 6.4)
    f = els.fissuracao(sec, False, arm, -9911.0, conc, 6.52, ES, 2.25, 0.4)
    assert f.mr == pytest.approx(3471, rel=2e-3)
    assert f.fissurada
    assert f.e2.x == pytest.approx(13.89, abs=0.01)
    assert f.e2.i == pytest.approx(101_548, rel=1e-3)
    # ysi = d − xII = 55 − 13,89 = 41,11 cm (a apostila escreve 41,31 e chega a 26,29 kN/cm²)
    assert f.sigma_s == pytest.approx(9911 / 101_548 * 41.11 * 6.52, rel=1e-3)
    assert f.h_tir == pytest.approx(15.8, abs=0.05)          # 6,4 + 7,5·1,25
    assert f.acri == pytest.approx(300.2, rel=2e-3)
    assert f.rho_r == pytest.approx(0.024983, rel=2e-3)
    assert f.wk == pytest.approx(0.11, abs=0.005) and f.ok


def test_fator_de_forma_e_secao_nao_fissurada():
    t = fx.secao(20.0, 50.0, 80.0, 10.0)
    assert els.fator_forma(t, True) == 1.2 and els.fator_forma(t, False) == 1.3
    assert els.fator_forma(fx.secao(20.0, 50.0), True) == 1.5
    sec, conc = fx.secao(20.0, 50.0), fx.concreto(25.0)
    arm = els.Armadura(3.0, 45.0, 0.0, 0.0, 10.0, 3.5)
    f = els.fissuracao(sec, True, arm, 1000.0, conc, 8.0, ES, 2.25, 0.3)
    assert not f.fissurada and f.wk == 0.0 and f.ok
    mod = els.modulo(25.0, "granito")
    fl = els.flecha(sec, True, arm, 1000.0, conc, mod, ES, "biapoiado", 400.0, 1.0, 250)
    assert fl.ei_eq == pytest.approx(mod.ecs / 10 * sec.inercia)


def test_sigma_s_na_barra_mais_tracionada():
    """σsi de 17.3.3.2 no centro da barra considerada: com duas camadas, a mais afastada da LN
    (d1) é a mais tracionada; xII e III seguem com As no centroide (D43). O Bastos (ex. 17.1)
    escreve ysi = distância da armadura ou barra i até a LN."""
    sec, conc = fx.secao(19.0, 60.0), fx.concreto(30.0)
    centro = els.Armadura(7.50, 55.0, 2.50, 3.0, 12.5, 6.4)
    camadas = els.Armadura(7.50, 55.0, 2.50, 3.0, 12.5, 6.4, 56.5)
    assert centro.d1 == 55.0 and camadas.d1 == 56.5
    f0 = els.fissuracao(sec, False, centro, -9911.0, conc, 6.52, ES, 2.25, 0.4)
    f1 = els.fissuracao(sec, False, camadas, -9911.0, conc, 6.52, ES, 2.25, 0.4)
    assert f1.e2.x == f0.e2.x and f1.e2.i == f0.e2.i
    razao = (56.5 - f0.e2.x) / (55.0 - f0.e2.x)
    assert f1.sigma_s == pytest.approx(f0.sigma_s * razao)
    assert f1.acri == f0.acri and f1.wk1 > f0.wk1 and f1.wk2 > f0.wk2
