"""U.10c2 — torção (17.5) e estribo único do lance para as cortantes e torções de todas as combinações.

Oráculos à mão (NBR 6118:2023 + Emenda 1:2026), fck = 30 MPa, CA-50, γc = 1,4, γs = 1,15:
  fct,m = 0,3·30^(2/3) = 2,8965 MPa; fcd = 21 428,6 kPa; αv2 = 1 − 30/250 = 0,88; fywd = 434 782,6 kPa.
Torção, θ = 45° (17.7.2.1, modelo I):
  seção vazada (17.5.1.4.1): A/u ≥ 2·c1 → he = A/u e Ae = (b − he)·(h − he); A/u < 2·c1 → he = A/u e Ae pelos eixos
  das barras de canto, (b − 2c1)·(h − 2c1) (Emenda 1);
  TRd2 = 0,5·αv2·fcd·Ae·he (17.5.1.5, sen 90° = 1); A90/s = TSd/(2·Ae·fywd); Asl/ue = TSd/(2·Ae·fywd) (17.5.1.6);
  ρmín = 0,2·fct,m/fywk (17.5.1.2).
"""
import math

import pytest

from estructo.pilares.transversal import (
    SolicitacaoTransversal,
    estribo_do_lance,
    torcao_modelo_i,
)

FCTM = 0.3 * 30 ** (2 / 3)              # MPa
FCD = 30_000 / 1.4
FYWD = 500_000 / 1.15
A5, A63 = math.pi * 0.005 ** 2 / 4, math.pi * 0.0063 ** 2 / 4


def test_torcao_seção_cheia_a_mao():
    """40 × 60, c1 = 4 cm: A/u = 0,24/2,0 = 0,12 ≥ 0,08 → he = 0,12; Ae = 0,28·0,48 = 0,1344; ue = 1,52."""
    t = torcao_modelo_i(tsd=-20.0, b=0.40, h=0.60, c1=0.04, fck=30.0)
    assert not t.pelos_cantos and t.tsd == 20.0
    assert (t.he, t.ae, t.ue) == pytest.approx((0.12, 0.1344, 1.52), rel=1e-9)
    assert t.trd2 == pytest.approx(0.5 * 0.88 * FCD * 0.1344 * 0.12, rel=1e-9)        # 152,1 kN·m
    assert t.a90_s == pytest.approx(20 / (2 * 0.1344 * FYWD), rel=1e-9)                # 1,71 cm²/m
    assert t.asl_ue == pytest.approx(t.a90_s, rel=1e-12)
    assert t.asl_ue_min == pytest.approx(0.2 * FCTM / 500 * 0.12, rel=1e-9)
    assert t.asl_total == pytest.approx(max(t.asl_ue, t.asl_ue_min) * 1.52, rel=1e-12)


def test_torcao_pelos_cantos_a_mao():
    """20 × 50, c1 = 0,03 + 0,005 + 0,005 = 0,04: A/u = 0,10/1,40 = 0,0714 < 0,08 → he = 0,0714 ≤ bw − 2c1 = 0,12;
    Ae = 0,12·0,42 = 0,0504; ue = 1,08; TSd = 10: A90/s = 10/(2·0,0504·434 782,6) = 2,28 cm²/m."""
    t = torcao_modelo_i(tsd=10.0, b=0.20, h=0.50, c1=0.04, fck=30.0)
    assert t.pelos_cantos
    assert (t.he, t.ae, t.ue) == pytest.approx((0.10 / 1.40, 0.0504, 1.08), rel=1e-9)
    assert t.trd2 == pytest.approx(0.5 * 0.88 * FCD * 0.0504 * (0.10 / 1.40), rel=1e-9)
    assert t.a90_s == pytest.approx(2.2818e-4, rel=1e-4)


def test_estribo_governado_pela_cortante_a_mao():
    """Vy = 200, N = 600, MSd,máx,x = 60 (Vc com M0 = (600/1,5)·W/Ac = 33,33); Vx = 0 com dispensa (17.4.1.1.2 c:
    σ = 6000 − 12,6/0,00333 = 2220 kPa > −0,7·fct,m).
    φ5 (d = 0,46): Vc0 = 0,6·1 448,25·0,20·0,46 = 79,94; Vc = 79,94·(1 + 33,33/60) = 124,35;
    Asw/s = (200 − 124,35)/(0,9·0,46·434 782,6) = 4,203 cm²/m, 2,101 por ramo → s = 0,19635/2,101 = 93 → 90 mm.
    φ6,3 (d = 0,4587): s ≈ 147 → 120 (18.4.3: 12φℓ); consumo 0,3117/12 > 0,19635/9: fica φ5 c/9."""
    sol = [SolicitacaoTransversal("C1", n=600.0, vx=0.0, vy=200.0, t=0.0, mx_max=60.0, my_max=12.6)]
    r = estribo_do_lance(sol, b=0.20, h=0.50, phi_l=10.0, cobrimento=0.03, fck=30.0)
    d = 0.46
    vc0 = 0.6 * 0.7 * FCTM * 1000 / 1.4 * 0.20 * d
    vc = vc0 * (1 + (400 * 0.20 * 0.25 / 6 / 0.10) / 60)
    por_ramo = (200 - vc) / (0.9 * d * FYWD) / 2
    assert math.floor(A5 / por_ramo * 1000 / 10) * 10 == 90                  # o oráculo à mão
    assert (r.phi_t, r.s) == (5.0, 90.0) and r.ok and r.governa == "área em y (C1)"
    c = r.combinacoes[0]
    assert c.por_ramo_y == pytest.approx(por_ramo, rel=1e-6) and c.por_ramo_x == 0.0 and c.torcao is None
    assert r.texto() == "φ5 c/9" and r.asl_torcao == 0.0


def test_estribo_com_torcao_a_mao():
    """Vx = 10, Vy = 50, T = 10 (combinação C2) com uma combinação C1 sem torção. Com torção vale o mínimo mesmo com a
    dispensa da cortante; mínimo por direção com o bw dela (D-239): em x (bw = 0,50) 0,2·2,8965/500·0,50/2 =
    2,90 cm²/m por ramo, maior que A90/s.
    Na direção x o estribo é exigido (torção), então vale também a 18.3.3.2: VSd ≤ 0,67·VRd2 → s ≤ 0,6·d, com
    d = 0,20 − (0,03 + φt + 0,005).
    φ5: s = mín(0,19635/2,90 = 68; 0,6·0,160 = 96; 120) → 60 mm (consumo 0,19635/6 = 3,27 cm²/m);
    φ6,3: c1 = 0,0413, Ae = 0,1174·0,4174 = 0,04900, A90/s = 2,35 < 2,90 → s = mín(108; 0,6·0,1587 = 95; 120) →
    90 mm (3,46); φ8: s = mín(174; 0,6·0,157 = 94; 120) → 90 (5,59). Fica φ5 c/6, pela área em x da C2."""
    sol = [SolicitacaoTransversal("C1", n=600.0, vx=10.0, vy=50.0, t=0.0, mx_max=18.0, my_max=12.6),
           SolicitacaoTransversal("C2", n=600.0, vx=10.0, vy=50.0, t=10.0, mx_max=18.0, my_max=12.6)]
    r = estribo_do_lance(sol, b=0.20, h=0.50, phi_l=10.0, cobrimento=0.03, fck=30.0)
    min_x = 0.2 * FCTM / 500 * 0.50 / 2
    assert math.floor(A5 / min_x * 1000 / 10) * 10 == 60 and A5 / 0.060 < A63 / 0.090
    assert (r.phi_t, r.s) == (5.0, 60.0) and r.governa == "área em x (C2)"
    c1, c2 = r.combinacoes
    assert c1.por_ramo_x == 0.0                       # sem torção a dispensa vale
    ae = (0.20 - 2 * 0.040) * (0.50 - 2 * 0.040)                   # φ5: c1 = 0,04
    assert c2.torcao.ae == pytest.approx(ae, rel=1e-9)
    assert c2.por_ramo_x == pytest.approx(min_x, rel=1e-9)
    assert c2.por_ramo_y == pytest.approx(10 / (2 * ae * FYWD), rel=1e-9)
    trd2 = 0.5 * 0.88 * FCD * ae * (0.10 / 1.40)
    assert c2.interacao_y == pytest.approx(50 / c2.cortante_y.vrd2 + 10 / trd2, rel=1e-9)   # 17.7.2.2
    assert r.ok and r.asl_torcao == pytest.approx(c2.torcao.asl_total, rel=1e-12) and "17.7.1.2" in r.porque


def test_bielas_reprovam_e_bitola_acima_de_bw_10():
    sol = [SolicitacaoTransversal("C1", n=600.0, vx=0.0, vy=300.0, t=30.0, mx_max=18.0, my_max=12.6)]
    r = estribo_do_lance(sol, b=0.20, h=0.50, phi_l=10.0, cobrimento=0.03, fck=30.0)
    assert not r.ok and r.combinacoes[0].interacao_y > 1.0
    sem_t = [SolicitacaoTransversal("C1", n=600.0, vx=0.0, vy=50.0, t=0.0, mx_max=18.0, my_max=12.6)]
    r = estribo_do_lance(sem_t, b=0.12, h=0.50, phi_l=10.0, cobrimento=0.03, fck=30.0, bitolas_t=(5.0, 12.5))
    assert (12.5, "φt > bw/10 = 12 mm (18.3.3.2)") in r.recusadas and r.phi_t == 5.0
    # 12 × 50 com torção: A/u = 4,84 cm > bw − 2·c1 = 4,0 cm; desde a D-1228 he fica em bw − 2·c1 = 4,0 cm
    # (17.5.1.4.1) e a seção passa a ser calculada, mas T = 30 kN·m pede estribo abaixo de 10 mm de espaçamento
    r = estribo_do_lance(sol, b=0.12, h=0.50, phi_l=10.0, cobrimento=0.03, fck=30.0, bitolas_t=(5.0,))
    assert r.phi_t is None and not r.ok and "espaçamento" in r.recusadas[0][1]
    with pytest.raises(ValueError):
        estribo_do_lance([], b=0.20, h=0.50, phi_l=10.0, cobrimento=0.03, fck=30.0)
