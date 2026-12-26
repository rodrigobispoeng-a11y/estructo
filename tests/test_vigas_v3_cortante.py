"""V.3 (D-281): testes de cortante e torção trazidos do VigaCalc (`tests/test_cortante.py` do FNSvigas, sem mudar
oráculo nem tolerância; os que passam pelo `viga.py` do app vêm com o V.5). Cortante e torção: exemplos do Bastos (apostilas de força cortante, nov. 2023, e de torção,
mai. 2024, ambas na NBR 6118:2023), coerência das fórmulas e entradas inválidas. kN e cm.

A apostila usa coeficientes arredondados (39,2 = 0,9·fywd; 0,87 no VRd2 do modelo II); as
tolerâncias cobrem esse arredondamento.
"""

import math

import pytest

from estructo.vigas import cortante as ct
from estructo.vigas.flexao import ErroEntrada
from estructo.vigas import flexao as fx
from estructo.vigas import torcao as tc

C25 = fx.concreto(25)


@pytest.mark.parametrize("modelo, theta, vrd2, vc, asw", [
    ("I", 45, 279.5, 49.6, 5.73),
    ("II", 30, 242.0, 22.9, 4.17),
    ("II", 40, None, None, 5.88),
    ("II", 45, None, None, 6.98),
])
def test_bastos_cortante_exemplo_1(modelo, theta, vrd2, vc, asw):
    """Exemplo 1 (p. 41 a 46 e Tabela 5.5): bw = 14, d = 46 cm, C25, VSd = 153,0 kN."""
    r = ct.dimensionar(14, 46, C25, 153.0, modelo, theta)
    if vrd2:
        assert r.vrd2 == pytest.approx(vrd2, abs=0.1)
        assert r.vc == pytest.approx(vc, abs=0.1)
    assert r.vc0 == pytest.approx(49.6, abs=0.05)
    assert 100 * r.asw_calc == pytest.approx(asw, rel=0.005)
    assert 100 * r.asw_min == pytest.approx(1.44, abs=0.005)
    assert r.s_max == pytest.approx(27.6) and r.st_max == pytest.approx(27.6)


@pytest.mark.parametrize("vsd, modelo, theta, vc, asw, minima", [
    (232.1, "I", 45, 153.9, 2.49, True),
    (262.1, "I", 45, 153.9, 3.45, False),
    (232.1, "II", 30, 133.8, 1.81, True),
    (262.1, "II", 30, 126.0, 2.51, True),
])
def test_bastos_cortante_exemplo_2(vsd, modelo, theta, vc, asw, minima):
    """Exemplo 2 (p. 49 a 53): bw = 25, d = 80 cm, C25, apoios A e B."""
    r = ct.dimensionar(25, 80, C25, vsd, modelo, theta)
    assert r.vrd2 == pytest.approx(867.9 if modelo == "I" else 751.6, abs=0.1)
    assert r.vc == pytest.approx(vc, abs=0.1)
    assert 100 * r.asw_calc == pytest.approx(asw, abs=0.015)
    assert 100 * r.asw_min == pytest.approx(2.56, abs=0.005)
    assert r.usa_minima == minima


def test_cortante_minima_modelo_i():
    """VSd,mín = Vc0 + Vsw,mín: 75,3 kN na apostila (coeficiente 0,117 da Tabela 5.2)."""
    r = ct.dimensionar(14, 46, C25, 153.0)
    assert r.vsd_min == pytest.approx(75.3, rel=0.005)


def test_cortante_minima_modelo_ii_e_autoconsistente():
    """No modelo II, Vc1 depende da própria cortante: com VSd = VSd,mín, a armadura calculada é
    exatamente a mínima. A apostila calcula Vc1 com o VSd do apoio (67,5 kN, a favor da
    segurança); o valor exato é maior."""
    r = ct.dimensionar(14, 46, C25, 153.0, "II", 30)
    no_limite = ct.dimensionar(14, 46, C25, r.vsd_min, "II", 30)
    assert no_limite.asw_calc == pytest.approx(no_limite.asw_min, rel=1e-9)
    assert r.vsd_min > 67.5


def test_espacamentos_com_cortante_alta():
    r = ct.dimensionar(14, 46, C25, 200.0)                # VSd > 0,67·VRd2 = 187 kN
    assert r.s_max == pytest.approx(0.3 * 46)
    assert r.st_max == pytest.approx(0.6 * 46)


def test_estribos_inclinados_modelo_i():
    vertical = ct.dimensionar(14, 46, C25, 153.0)
    inclinado = ct.dimensionar(14, 46, C25, 153.0, alpha=45)
    assert inclinado.asw_calc == pytest.approx(vertical.asw_calc / math.sqrt(2))
    assert inclinado.asw_min == pytest.approx(vertical.asw_min * math.sin(math.radians(45)))


def test_bielas_esmagadas():
    r = ct.dimensionar(14, 46, C25, 300.0)
    assert not r.ok
    assert any("VRd2" in a for a in r.avisos)


@pytest.mark.parametrize("kw, trecho", [
    (dict(modelo="II", theta=25), "30° e 45°"),
    (dict(alpha=30), "45° e 90°"),
    (dict(modelo="III"), "I ou II"),
])
def test_cortante_entradas_invalidas(kw, trecho):
    with pytest.raises(fx.ErroEntrada, match=trecho):
        ct.dimensionar(14, 46, C25, 100.0, **kw)


def test_bastos_torcao_exemplo_1():
    """Torção, exemplo 1, viga V1 (p. 33 a 37): 35 × 50, d = 46 cm, C25, VSd = 83,4 kN,
    TSd = 6.808 kN·cm, modelo II com θ = 38°, he = 10 cm, c1 = 4,125 cm."""
    v = ct.dimensionar(35, 46, C25, 83.4, "II", 38)
    assert v.vc == pytest.approx(123.9, abs=0.1)              # VSd < Vc0: Vc1 = Vc0
    assert v.vrd2 == pytest.approx(679.5, rel=0.003)          # apostila com o coeficiente 0,87
    t = tc.dimensionar(35, 50, C25, 6808, 38, 4.125, he=10, cortante=v)
    assert t.parede.ae == pytest.approx(1000) and t.parede.ue == pytest.approx(130)
    assert t.trd2 == pytest.approx(7797, abs=1)
    assert t.interacao == pytest.approx(0.996, abs=0.002)
    assert 100 * t.asl == pytest.approx(10.02, abs=0.01)
    assert 100 * t.a90 == pytest.approx(6.12, abs=0.01)
    assert 100 * t.asl_min == pytest.approx(1.03, abs=0.01)
    assert t.asl_face(True) == pytest.approx(2.51, abs=0.01)
    assert t.asl_face(False) == pytest.approx(4.01, abs=0.01)
    assert t.asl_total == pytest.approx(13.03, abs=0.01)
    # estribos: mínima da cortante por ramo + A90/s = 0,0179 + 0,0612 = 0,0791 cm²/cm
    e = tc.estribos(v, t, 10, 2, 2.5)
    assert e.por_ramo == pytest.approx(0.0791, abs=0.0001)
    assert e.s_calc == pytest.approx(0.785 / 0.0791, rel=0.002)    # 10,1 cm com 0,80 cm²


def test_bastos_torcao_exemplo_2_parede_pelos_cantos():
    """Torção, exemplo 2 (p. 51 a 53): 19 × 40, C30, TSd = 1.436 kN·cm, θ = 45°, c1 = 3,925 cm.
    A/u = 6,4 < 2·c1: he = A/u e Ae pelos eixos das barras de canto. A apostila arredonda 2·c1
    para 7,9 cm (Ae = 356,3 cm², TRd2 = 2.150 kN·cm); o exato fica 1,2 % acima."""
    t = tc.dimensionar(19, 40, fx.concreto(30), 1436, 45, 3.925)
    assert t.parede.pelos_cantos
    assert t.parede.he == pytest.approx(760 / 118)
    assert t.parede.ae == pytest.approx(356.3, rel=0.01)
    assert t.parede.ue == pytest.approx(86.4, rel=0.005)
    assert t.trd2 == pytest.approx(2150.0, rel=0.015)
    assert 100 * t.asl == pytest.approx(4.63, rel=0.01)
    assert t.a90 == pytest.approx(t.asl)                       # θ = 45°
    assert any("A/u" in a for a in t.avisos)


def test_torcao_he_fora_dos_limites():
    with pytest.raises(fx.ErroEntrada, match="he deve ficar entre"):
        tc.dimensionar(35, 50, C25, 6808, 38, 4.125, he=12)
    with pytest.raises(fx.ErroEntrada, match="bw − 2·c1"):
        tc.parede(8, 60, 4.0)                                  # bw = 2·c1: sem núcleo entre as barras de canto


def test_torcao_viga_estreita_he_limitado_a_bw_menos_2c1():
    """D-1228 (VI.10b8): NBR 6118:2023 + Emenda 1, 17.5.1.4.1, «he = A/u ≤ bw − 2·c1» como limite de he.
    Oráculo à mão: 12 × 60, c1 = 4,0 cm, C25, θ = 45°, TSd = 300 kN·cm, fywk = 500 MPa.
    A = 720 cm², u = 144 cm, A/u = 5,0 cm < 2·c1 = 8,0 cm (pelos cantos) e > bw − 2·c1 = 4,0 cm → he = 4,0 cm.
    Ae = (12 − 8)·(60 − 8) = 4·52 = 208 cm²; ue = 2·(4 + 52) = 112 cm.
    TRd2 = 0,5·αv2·fcd·Ae·he·sen 90° = 0,5·0,9·(2,5/1,4)·208·4,0 = 668,57 kN·cm (αv2 = 1 − 25/250 = 0,9).
    A90/s = TSd·tg θ/(2·Ae·fywd) = 300/(2·208·43,478) = 0,016587 cm²/cm = Asl/ue (θ = 45°).
    Mínima: ρ = 0,2·fctm/fywk = 0,2·0,3·25^(2/3)/500 = 1,0260e-3 (fctm = 2,565 MPa); Asl,mín/ue = ρ·A/u = 5,130e-3 cm²/cm
    (com he limitado, a mínima fica com A/u, conservador)."""
    p = tc.parede(12, 60, 4.0)
    assert p.pelos_cantos and p.he_limitado
    assert p.he == pytest.approx(4.0)
    assert p.ae == pytest.approx(208.0) and p.ue == pytest.approx(112.0)
    t = tc.dimensionar(12, 60, C25, 300, 45, 4.0)
    assert t.trd2 == pytest.approx(668.57, abs=0.01)
    assert t.a90 == pytest.approx(0.016587, abs=1e-6)
    assert t.asl == pytest.approx(t.a90)
    assert t.rho_min == pytest.approx(0.2 * 0.3 * 25 ** (2 / 3) / 500, rel=1e-4)
    assert t.asl_min == pytest.approx(t.rho_min * 5.0)
    assert any("D-1228" in a for a in t.avisos)
    # 10 × 40, c1 = 3,3 cm (cobrimento 2,0 cm, como nas obras reais): A/u = 400/100 = 4,0 > bw − 2·c1 = 3,4 → he = 3,4
    q = tc.parede(10, 40, 3.3)
    assert q.he == pytest.approx(3.4) and q.ae == pytest.approx(3.4 * 33.4)
    # sem o limite (A/u ≤ bw − 2·c1) nada muda: 19 × 40 do Bastos continua com he = A/u
    assert not tc.parede(19, 40, 3.925).he_limitado


def test_torcao_exige_mesmo_theta_e_estribo_vertical():
    v = ct.dimensionar(35, 46, C25, 83.4, "II", 38)
    with pytest.raises(fx.ErroEntrada, match="mesmo θ"):
        tc.dimensionar(35, 50, C25, 6808, 45, 4.125, cortante=v)
    v45 = ct.dimensionar(35, 46, C25, 83.4, alpha=60)
    with pytest.raises(fx.ErroEntrada, match="α = 90°"):
        tc.dimensionar(35, 50, C25, 6808, 45, 4.125, cortante=v45)


def test_taxa_minima_de_torcao_limita_fywk_a_500():
    t = tc.dimensionar(35, 50, C25, 6808, 45, 4.125, fywk=600)
    assert t.rho_min == pytest.approx(0.2 * C25.fctm / 500)
    assert t.fywd == pytest.approx(ct.FYWD_MAX)                # 600/1,15 > 435 MPa


def test_estribos_sem_torcao_respeitam_minima_e_smax():
    v = ct.dimensionar(20, 46, C25, 73.4, "II", 38)            # torção, ex. 1, viga V2
    assert v.usa_minima
    assert 100 * v.asw_min == pytest.approx(2.05, abs=0.005)
    e = tc.estribos(v, None, 5, 2, 2.5)
    assert e.s_calc == pytest.approx(2 * 0.19635 / v.asw_min, rel=1e-3)   # 19,5 cm na apostila
    assert e.s == 19.0
    assert e.total >= v.asw_min
    e4 = tc.estribos(v, None, 5, 4, 2.5)
    assert e4.s == 27.5                                        # smáx = 27,6 cm, em 0,5 cm


def test_decalagem_do_diagrama():
    """Bastos, Torção, viga V1 (C35, bw = 19, d = 56): VSd = 140,6 kN > Vc0 = 102,1 kN dá
    0,5·56·140,6/38,5 = 102 cm, limitado a d = 56 cm (17.4.2.2 c)."""
    conc = fx.concreto(35.0)
    r = ct.dimensionar(19.0, 56.0, conc, 140.6)
    assert r.vc == pytest.approx(102.1, rel=0.005)          # fctd arredondado a 0,160
    assert r.a_l == pytest.approx(56.0)
    # VSd ≤ Vc: aℓ = d pela norma (a apostila adota 0,5d; D18)
    assert ct.dimensionar(19.0, 36.0, fx.concreto(30.0), 52.5).a_l == pytest.approx(36.0)
    # entre os limites: Bastos, cortante, exemplo 1 (VSd = 153, Vc = 49,6, d = 46)
    r = ct.dimensionar(14.0, 46.0, fx.concreto(20.0), 153.0)
    assert r.a_l == pytest.approx(46.0 * 153.0 / (2 * (153.0 - r.vc)), rel=1e-9)
    assert 0.5 * 46 < r.a_l < 46
    # modelo II, θ = 30°: 0,5d·[VSd/(VSd − Vc1)·cotg θ] ≤ d
    r2 = ct.dimensionar(14.0, 46.0, fx.concreto(20.0), 153.0, ct.MODELO_II, 30.0)
    esperado = 0.5 * 46.0 * 153.0 / (153.0 - r2.vc) * math.sqrt(3.0)
    assert r2.a_l == pytest.approx(min(max(esperado, 23.0), 46.0))
    # estribos a 45°: mínimo 0,2d
    r3 = ct.dimensionar(14.0, 46.0, fx.concreto(20.0), 300.0, alpha=45.0)
    assert r3.a_l >= 0.2 * 46.0 - 1e-9


def test_cortante_reduzida_so_nos_estribos():
    """17.4.1.2.1: o VSd reduzido entra em Vc1 e Vsw; bielas, smáx e aℓ com o VSd inteiro."""
    cheio = ct.dimensionar(20.0, 45.0, C25, 150.0, "II", 30.0)
    red = ct.dimensionar(20.0, 45.0, C25, 150.0, "II", 30.0, vsd_asw=110.0)
    menor = ct.dimensionar(20.0, 45.0, C25, 110.0, "II", 30.0)
    assert red.asw_calc == pytest.approx(menor.asw_calc)
    assert red.vc == pytest.approx(menor.vc)
    assert red.vsd == 150.0 and red.vrd2 == cheio.vrd2 and red.s_max == cheio.s_max
    assert red.vsd_estribos == 110.0 and cheio.vsd_estribos == 150.0
    # o reduzido nunca passa do inteiro
    assert ct.dimensionar(20.0, 45.0, C25, 100.0, vsd_asw=130.0).vsd_estribos == 100.0


def test_suspensao_exemplos_do_bastos():
    """18.3.6 (D42), gabarito em Bastos, Cortante, exemplos 5.15: viga apoiada de 60 cm com as
    faces superiores juntas a uma de apoio de 85 cm, 150 kN: As = (60/85)·1,4·150/43,48 =
    3,41 cm²; faces inferiores no mesmo nível, 300 kN: As = 1,4·300/43,48 = 9,66 cm²."""
    a = ct.suspensao("V5", ct.APOIO, ct.SUPERIORES, 150.0, 85.0, 60.0, 0.0, True)
    assert a.as_total == pytest.approx(3.41, abs=0.005)
    assert a.fator == pytest.approx(60 / 85) and a.hd == pytest.approx(25.0)
    assert a.fracao == 0.75 and a.as_viga == pytest.approx(0.75 * a.as_total)
    assert a.extensao == 85.0                     # h,apoio, metade de cada lado
    b = ct.suspensao("V2", ct.APOIO, ct.INFERIORES, 300.0, 120.0, 120.0, 0.0, True)
    assert b.as_total == pytest.approx(9.66, abs=0.005) and b.fator == 1.0
    # a viga apoiada fica com 25 %, em h/2 quando termina no cruzamento
    c = ct.suspensao("V9", ct.APOIADA, ct.INFERIORES, 300.0, 60.0, 120.0, 0.0, False)
    assert c.h_apoio == 120.0 and c.h_apoiada == 60.0
    assert c.as_viga == pytest.approx(0.25 * 9.66, abs=0.005) and c.extensao == 30.0


def test_suspensao_pendurada():
    """Apoiada pendurada: As1 = Fd/fywd na apoiada, na largura b da viga de apoio; As2 =
    Fd/(2·fywd) na de apoio. Faces superiores juntas com a apoiada mais alta: pendurada."""
    p = ct.suspensao("V3", ct.APOIADA, ct.PENDURADA, 100.0, 70.0, 50.0, 20.0, False)
    assert p.as_viga == pytest.approx(140.0 / 43.478, rel=1e-3) and p.extensao == 20.0
    q = ct.suspensao("V3", ct.APOIO, ct.PENDURADA, 100.0, 50.0, 70.0, 0.0, True)
    assert q.as_viga == pytest.approx(140.0 / 43.478 / 2, rel=1e-3) and q.extensao == 50.0
    r = ct.suspensao("V3", ct.APOIADA, ct.SUPERIORES, 100.0, 70.0, 50.0, 20.0, False)
    assert r.nivel == ct.PENDURADA and r.avisos
    with pytest.raises(ErroEntrada):
        ct.suspensao("V3", ct.APOIADA, ct.PENDURADA, 100.0, 70.0, 50.0, 0.0, False)
