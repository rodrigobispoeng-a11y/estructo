"""U.10c1 — estribos (18.4.3), grampos (18.2.4) e cortante pelo modelo I (17.4.2.2) no pilar.

Oráculo: a norma aplicada à mão em cada caso (contas no próprio teste). Seção 20 × 50, C30, CA-50, c = 3 cm, estribo
φ 5, barras φ 16: cortante no plano da altura 0,50 → bw = 0,20, d = 0,50 − (0,03 + 0,005 + 0,008) = 0,457 m.
  αv2 = 1 − 30/250 = 0,88; fcd = 30 000/1,4 = 21 428,6 kPa; VRd2 = 0,27·0,88·21 428,6·0,20·0,457 = 465,35 kN
  fct,m = 0,3·30^(2/3) = 2,8965 MPa; fctd = 0,7·2,8965/1,4 = 1,44825 MPa; Vc0 = 0,6·1448,25·0,20·0,457 = 79,42 kN
  Ac = 0,10 m², W = 0,20·0,50²/6 = 0,0083333 m³
"""
import pytest

from estructo.concreto.secao import Barra
from estructo.pilares.transversal import (
    altura_util,
    barras_sem_protecao,
    cortante_modelo_i,
    estribo_18_4_3,
)

D = 0.457
VRD2 = 0.27 * 0.88 * (30_000 / 1.4) * 0.20 * D
VC0 = 0.6 * (0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1000) * 0.20 * D


def test_estribos_18_4_3_a_mao():
    # φℓ 16 em 20 × 50: φt ≥ máx(5; 4) = 5; s ≤ mín(200; 200; 12·16 = 192) = 192 mm
    e = estribo_18_4_3(16.0, 0.20)
    assert (e.phi_t_min, e.s_max) == pytest.approx((5.0, 192.0))
    # φℓ 25 com φt 5 < 25/4, mesmo aço declarado: s ≤ 90 000·25/(25·500) = 180 mm (e mín(200; 200; 300)). Sem
    # declarar, o φ5 é CA-60 e a longitudinal CA-50: recusado (A9 do CT-D4, test_pilar_estribo_mesmo_aco)
    e = estribo_18_4_3(25.0, 0.20, phi_t_mm=5.0, mesmo_aco=True)
    assert e.s_max == pytest.approx(180.0)
    with pytest.raises(ValueError):                      # alternativa só com o mesmo aço
        estribo_18_4_3(25.0, 0.20, phi_t_mm=5.0, mesmo_aco=False)
    # CA-25: 24φ; seção de 15 cm governa: mín(200; 150; 24·10 = 240) = 150
    assert estribo_18_4_3(10.0, 0.15, aco="CA-25").s_max == pytest.approx(150.0)
    assert altura_util(0.50, 0.03, 5.0, 16.0) == pytest.approx(D)


def test_cortante_modelo_i_a_mao():
    assert VRD2 == pytest.approx(465.35, abs=0.05) and VC0 == pytest.approx(79.42, abs=0.02)
    kw = {"bw": 0.20, "h": 0.50, "d": D, "fck": 30.0}
    # tração de pequena excentricidade: N = −500, M = 5 → e = 0,01 ≤ d − h/2 = 0,207 → Vc = 0;
    # Asw/s = 60/(0,9·0,457·434 783) = 3,355 cm²/m > mín 0,2·2,8965/500·0,20 = 2,317 cm²/m
    c = cortante_modelo_i(vsd=60.0, n_sd=-500.0, m_sd=5.0, **kw)
    assert c.vc == 0.0 and c.asw_s == pytest.approx(60 / (0.9 * D * 500_000 / 1.15))
    assert c.asw_s_min == pytest.approx(0.2 * 2.8965 / 500 * 0.20, rel=1e-4) and not c.dispensa_minimo
    # flexo-tração: e_s = d − h/2 = 0,457 − 0,25 = 0,207 m. N = −100, M = 10 → e = 0,10 ≤ 0,207: pequena
    # excentricidade, as duas armaduras tracionadas no ELU → Vc = 0. N = −100, M = 30 → e = 0,30 > 0,207: a linha
    # neutra corta a seção → Vc = Vc0
    assert cortante_modelo_i(vsd=60.0, n_sd=-100.0, m_sd=10.0, **kw).vc == 0.0
    assert cortante_modelo_i(vsd=60.0, n_sd=-100.0, m_sd=30.0, **kw).vc == pytest.approx(VC0)
    # flexão simples: Vc = Vc0; sem compressão não há dispensa (17.4.1.1.2 c pede pilar comprimido): VSd = 30 < Vc0
    c = cortante_modelo_i(vsd=30.0, n_sd=0.0, m_sd=5.0, **kw)
    assert c.vc == pytest.approx(VC0) and not c.dispensa_minimo and c.asw_s == pytest.approx(c.asw_s_min)
    assert not cortante_modelo_i(vsd=30.0, n_sd=-10.0, m_sd=5.0, **kw).dispensa_minimo
    # flexo-compressão com N(γf = 1) = 600/1,4 = 428,57: M = 30 → M0 = 428,57·W/Ac = 35,71 → Vc0·(1 + 35,71/30) =
    # 2,19·Vc0 → 2·Vc0;
    # σ mín = 6000 − 3600 > 0 e VSd ≤ Vc → só o mínimo da Seção 18 (17.4.1.1.2 c)
    c = cortante_modelo_i(vsd=60.0, n_sd=600.0, m_sd=30.0, n_gama_1=600.0 / 1.4, **kw)
    assert c.vc == pytest.approx(2 * VC0) and c.asw_s_calc == 0.0 and c.dispensa_minimo and c.asw_s == 0.0
    # sem o N com γf = 1: Nd/1,5 = 400 → M = 80: M0 = 400·W/Ac = 400/12 = 33,33, M0/M = 0,4167 → Vc = 1,4167·Vc0;
    # σ mín = 6000 − 9600 = −3600 kPa, além de fctk,inf = 2027,6 kPa → sem dispensa
    c = cortante_modelo_i(vsd=60.0, n_sd=600.0, m_sd=80.0, **kw)
    assert c.vc == pytest.approx(VC0 * (1 + 400 / 12 / 80)) and not c.dispensa_minimo
    # compressão sem momento: o limite da expressão, 2·Vc0
    assert cortante_modelo_i(vsd=60.0, n_sd=600.0, m_sd=0.0, **kw).vc == pytest.approx(2 * VC0)
    # 18.3.3.2: VSd ≤ 0,67·VRd2 → s ≤ 0,6·457 = 274 mm; VSd ≤ 0,20·VRd2 (60 ≤ 93) → st ≤ mín(457; 800) = 457
    assert (c.s_max, c.st_max) == pytest.approx((274.2, 457.0))
    # VSd = 400 > 0,67·VRd2 = 311,8 → s ≤ mín(0,3·457; 200) = 137,1; st ≤ mín(0,6·457; 350) = 274,2
    c = cortante_modelo_i(vsd=400.0, n_sd=600.0, m_sd=80.0, **kw)
    assert (c.s_max, c.st_max) == pytest.approx((137.1, 274.2)) and c.ok_biela
    assert not cortante_modelo_i(vsd=470.0, n_sd=600.0, m_sd=80.0, **kw).ok_biela


def test_grampos_18_2_4_a_mao():
    """Eixos dos cantos em y = ±0,207: com 3 por face a do meio fica a 207 mm do canto > 20·5 = 100 mm → grampo;
    em 20 × 30 (cantos ±0,107) fica a 107 mm: com φt 5 precisa (107 > 100), com φt 6,3 não (107 ≤ 126)."""
    def barras(ay, ny):
        ys = [-ay + 2 * ay * k / (ny - 1) for k in range(ny)]
        return [Barra(x, y, 16.0) for x in (-0.057, 0.057) for y in ys]
    b3 = barras(0.207, 3)
    assert barras_sem_protecao(b3, phi_t_mm=5.0) == [1, 4]
    b30 = barras(0.107, 3)
    assert barras_sem_protecao(b30, phi_t_mm=5.0) == [1, 4]
    assert barras_sem_protecao(b30, phi_t_mm=6.3) == []
    # três barras a até 20φt do mesmo canto (mais de duas além da de canto): nenhuma fica protegida
    ys = [-0.207, -0.18, -0.15, -0.12, 0.207]
    b = [Barra(x, y, 10.0) for x in (-0.057, 0.057) for y in ys]
    assert barras_sem_protecao(b, phi_t_mm=5.0) == [1, 2, 3, 6, 7, 8]
