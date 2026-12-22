"""V.13: calculadora de viga de concreto armado (D-289): só a seção e os esforços na seção.

Oráculos à mão no próprio teste (bloco retangular de 17.2.2, cortante do modelo I de 17.4.2.2, estádio II e abertura
de fissuras de 17.3.3.2) e o 1º exemplo do Bastos (Flexão normal simples, Unesp, 2015, p. 18: 20/50, d = 47 cm, C20,
Md = 140 kN·m → As = 8,10 cm²)."""
from __future__ import annotations

import math

import pytest

from estructo.vigas import calculadora as calc
from estructo.vigas import flexao as fx

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")


def test_bastos_e_verificacao_com_o_arranjo_real():
    """d′ estimado = 1,7 + 0,5 + 1,6/2 = 3,0 cm → As = 8,10 cm² (Bastos). Com Ø16: 5 barras (10,05 cm²). Na alma de
    20 cm, livre = 20 − 2·(1,7 + 0,5) = 15,6 cm, ah,mín = máx(2; 1,6; 1,2·1,9) = 2,28 cm: cabem 4 por camada, então
    3 + 2 (sem camada de uma barra). Camadas a 3,0 e 3,0 + 1,6 + 2,0 = 6,6 cm da face: cg = 4,44 cm, d = 45,56 cm.
    MRd: As·fyd = 0,85·fcd·0,8x·bw → x; as duas camadas escoam; MRd = As·fyd·(d − 0,4x)."""
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.50, fck=20, md=140.0, cobrimento=0.017, phi=16.0))
    assert r.flexao.as_calc == pytest.approx(8.10, abs=0.005)
    assert r.arranjo.n == 5 and r.arranjo.por_camada == [3, 2]
    area = 5 * math.pi * 1.6 ** 2 / 4
    fyd, fcd = 50 / 1.15, 2.0 / 1.4
    x = area * fyd / (0.85 * fcd * 0.8 * 20)
    d = 50 - (3 * 3.0 + 2 * 6.6) / 5
    eps_camada2 = 3.5e-3 * (50 - 6.6 - x) / x
    assert eps_camada2 > fyd / 21000
    assert r.verificacao.d == pytest.approx(d)
    assert r.verificacao.mrd / 100 == pytest.approx(area * fyd * (d - 0.4 * x) / 100, rel=1e-6)
    assert r.pele is None                                      # h ≤ 60 cm


def test_cortante_com_o_d_real_e_torcao():
    """Mesma seção, Vd = 100 kN: Vc0 = 0,6·fctd·bw·d, fctd = 0,7·0,3·fck^(2/3)/1,4; Asw/s = (Vd − Vc0)/(0,9·d·fywd).
    Td = 8 kN·m: c1 = 1,7 + 0,5 + 0,8 = 3,0 cm, he = A/u = 1000/140 ≥ 2·c1, Ae = (bw − he)(h − he),
    A90/s = Td·tg 45°/(2·Ae·fywd) por ramo; interação VSd/VRd2 + TSd/TRd2 (17.7.2.2)."""
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.50, fck=20, md=140.0, vd=100.0, td=8.0, cobrimento=0.017,
                                      phi=16.0))
    d = 50 - 4.44
    fctd = 0.7 * 0.3 * 20 ** (2 / 3) / 1.4 / 10
    vc0 = 0.6 * fctd * 20 * d
    fywd = 50 / 1.15
    assert r.cortante.d == pytest.approx(d)
    assert r.cortante.asw_calc == pytest.approx((100 - vc0) / (0.9 * d * fywd), rel=1e-9)
    he = 20 * 50 / 140
    ae = (20 - he) * (50 - he)
    assert r.torcao.a90 == pytest.approx(800 / (2 * ae * fywd), rel=1e-9)
    av2 = 1 - 20 / 250
    vrd2 = 0.27 * av2 * (2.0 / 1.4) * 20 * d
    trd2 = 0.5 * av2 * (2.0 / 1.4) * ae * he * math.sin(math.radians(90))
    assert r.torcao.interacao == pytest.approx(100 / vrd2 + 800 / trd2, rel=1e-9)
    assert r.estribos.por_ramo == pytest.approx(r.cortante.asw / 2 + r.torcao.a90, rel=1e-12)


def test_fissuracao_pelo_estadio_ii_a_mao():
    """20/50, C25, Ø12,5, c = 2,5, Øt = 5 mm, Md = 80 kN·m, M,freq = 40 kN·m, CA-50, granito, CAA II (wk,lim = 0,3).
    Estádio II (rede de uma camada): bw·x²/2 = αe·As·(d − x), III = bw·x³/3 + αe·As·(d − x)²; σs = αe·M·(d − x)/III.
    αe = Es/Ecs, Ecs = αi·5600·√fck (8.2.8), αi = 0,8 + 0,2·fck/80. Mr = α·fct·Ic/yt com fct = 0,7·fctm e α = 1,5.
    Área de envolvimento: bw·mín(c + Øt + Ø/2 + 7,5Ø; h − x); wk1 = Ø/(12,5η1)·σs/Es·(4/ρr + 45),
    wk2 = Ø/(12,5η1)·σs/Es·3σs/fctm (17.3.3.2), wk = mín(wk1, wk2)."""
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.50, fck=25, md=80.0, m_freq=40.0, cobrimento=0.025, phi=12.5))
    arr = r.arranjo
    assert arr.camadas == 1                                     # premissa do oráculo de uma camada
    as_ = arr.area
    d = 50 - (2.5 + 0.5 + 0.625)
    es = 21000.0
    ecs = (0.8 + 0.2 * 25 / 80) * 5600 * math.sqrt(25) / 10       # kN/cm²
    ae = es / ecs
    a, b, cc = 20 / 2, ae * as_, -ae * as_ * d
    x = (-b + math.sqrt(b * b - 4 * a * cc)) / (2 * a)
    i2 = 20 * x ** 3 / 3 + ae * as_ * (d - x) ** 2
    m = 4000.0
    sigma = ae * m * (d - x) / i2
    fctm = 0.3 * 25 ** (2 / 3)
    mr = 1.5 * 0.7 * fctm / 10 * (20 * 50 ** 3 / 12) / 25
    assert m > mr
    acri = 20 * min((2.5 + 0.5 + 0.625) + 7.5 * 1.25, 50 - x)     # prof. da camada única + 7,5Ø
    rho = as_ / acri
    base = 12.5 / (12.5 * 2.25) * sigma / es
    wk = min(base * (4 / rho + 45), base * 3 * sigma / (fctm / 10))
    f = r.fissuracao
    assert f.e2.x == pytest.approx(x, rel=1e-9)
    assert f.sigma_s == pytest.approx(sigma, rel=1e-9)
    assert f.mr == pytest.approx(mr, rel=1e-9)
    assert f.wk == pytest.approx(wk, rel=1e-9)
    assert f.wk_lim == 0.3


def test_momento_negativo_e_so_cortante():
    """Md negativo: tracionadas em cima; a verificação usa a mesma seção com a face de cima tracionada (MRd ≥ |Md|).
    Sem Md, só cortante: d = h − d′ estimado e nenhuma flexão."""
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.60, fck=30, md=-150.0))
    assert not r.flexao.positivo and r.verificacao.mrd / 100 >= 150.0 - 1e-6 and r.ok
    assert r.pele is None
    so_v = calc.calcular(calc.DadosSecao(bw=0.20, h=0.50, fck=25, vd=80.0))
    assert so_v.flexao is None and so_v.arranjo is None
    assert so_v.cortante.d == pytest.approx(50 - (3.0 + 0.5 + 0.8))
    with pytest.raises(fx.ErroEntrada, match="mesmo sinal"):
        calc.calcular(calc.DadosSecao(bw=0.20, h=0.50, fck=25, md=80.0, m_freq=-40.0))


def test_pele_na_viga_alta():
    """h = 80 cm > 60: pele de 0,10 % de bw·h por face = 1,6 cm² (17.3.5.2.3), com Ø8 → 4 barras por face (2,01 cm²)."""
    r = calc.calcular(calc.DadosSecao(bw=0.20, h=0.80, fck=25, md=200.0))
    assert r.pele.area_face == pytest.approx(1.6) and r.pele.n_face >= 4 and r.pele.s <= 20.0 + 1e-9
