"""PRE.6c: rigidez da ligação viga-pilar pela NBR 9062:2017 (5.1.2.6 a 5.1.2.10) e o fator f do pórtico (D-2783).

Oráculo à mão, o exemplo da ADR-0022: viga 30 × 60 C40, 4 ø20 em cima, d = 55 cm, La = 15 cm, L = 8,00 m, Lef = 7,70 m, tipologia 1.
  As = 4 · 3,14159 = 12,566 cm²;  Led = 25 · 2,0 + 15 = 65 cm
  Rsec = 0,75 · 12,566e-4 · 210e6 · 0,55² / 0,65 = 92 111 kN·m/rad
  I = 0,30 · 0,60³ / 12 = 5,4e-3 m⁴;  Eci = 5600 · √40 = 35 417,5 MPa;  Ecs = 0,9 · Eci = 31 875,8 MPa
  (EI)sec = 0,5 · 35 417,5e3 · 5,4e-3 = 95 627 kN·m²;  (EI)barra = 172 129 kN·m²
  αR = 1/[1 + 3 · 95 627/(92 111 · 7,70)] = 1/1,40449 = 0,7120
  f = 1/[1 + 3 · 172 129/(92 111 · 8,00)] = 1/1,70077 = 0,5880
  My,lim = 0,9 · 12,566e-4 · 500e3 · 0,55 = 311,0 kN·m
"""
from dataclasses import replace

import pytest

from estructo.concreto import ligacao_viga_pilar as lv

ADR = lv.DadosLigacao(tipologia=1, n_dentro=4, phi_dentro=20.0, n_fora=0, b=0.30, h=0.60, d_linha=0.05, fck=40.0, vao=8.0,
                      lef=7.70, la=0.15, msd_rig=200.0)


def test_exemplo_da_adr_0022():
    r = lv.calcular(ADR)
    assert r.rsec == pytest.approx(92111, rel=1e-3)
    assert r.alfa_r == pytest.approx(0.7120, abs=2e-4) and r.classe == lv.SEMIRRIGIDA
    assert r.fator == pytest.approx(0.5880, abs=2e-4)
    assert r.my_lim == pytest.approx(311.0, abs=0.1)
    assert r.ok and r.limite_momento == r.my_lim


def test_f_e_alfa_pela_conversao_da_d2783():
    """D-2783: αR = 0,50, αi = 0,875, Lef = 0,95·L: 1/f − 1 = 1 · 0,875/0,5 · 0,95 = 1,6625; f = 0,3756. αi = 0,875 é fck 30."""
    assert lv.fator_do_alfa(0.50, 30.0, 0.95) == pytest.approx(0.3756, abs=1e-4)
    assert lv.alfa_do_fator(0.3756, 30.0, 0.95) == pytest.approx(0.50, abs=1e-4)
    assert (lv.fator_do_alfa(0.0, 30.0, 1.0), lv.alfa_do_fator(1.0, 30.0, 1.0)) == (0.0, 1.0)
    r = lv.calcular(ADR)
    assert lv.fator_do_alfa(r.alfa_r, 40.0, 7.70 / 8.0) == pytest.approx(r.fator, rel=1e-9)


@pytest.mark.parametrize("tipologia, luva, k, led", (
    (1, False, 0.75, 0.65), (2, False, 1.00, 0.55), (3, True, 0.75, 0.75), (5, True, 0.85, 0.75),
    (6, False, 0.75, 0.50), (6, True, 0.75, 0.60)))
def test_rigidez_de_cada_tipologia(tipologia, luva, k, led):
    """Tabela do 5.1.2.10 com φ = 2 cm e La = 15 cm: 25φ, 20φ ou 30φ, com ou sem La. As·Es·d² = 12,566e-4 · 210e6 · 0,3025."""
    r = lv.calcular(replace(ADR, tipologia=tipologia, luva=luva))
    assert r.led == pytest.approx(led)
    assert r.rsec == pytest.approx(k * 79829.0 / led, rel=1e-4)


def test_luva_com_chapa_soldada_vale_como_rigida():
    """Tipologia 4: αR = 0,85 adotado. 1/f − 1 = (0,15/0,85) · (0,9/0,5) · (7,7/8) = 0,30574; f = 0,7659. Limite 0,85 · 311,0 = 264,4."""
    r = lv.calcular(replace(ADR, tipologia=4))
    assert (r.alfa_r, r.classe) == (0.85, lv.RIGIDA) and r.fator == pytest.approx(0.7659, abs=1e-4)
    assert r.limite_momento == pytest.approx(264.4, abs=0.1) and r.ok
    assert not lv.calcular(replace(ADR, tipologia=4, msd_rig=270.0)).ok
    assert lv.calcular(replace(ADR, msd_rig=270.0)).ok                      # a semirrígida vai até My,lim


def test_ligacao_fraca_e_articulada_e_o_fator_e_zero():
    """2 ø10 numa viga 40 × 90: Rsec = 0,75 · 1,5708e-4 · 210e6 · 0,85²/0,40 = 44 687; (EI)sec = 430 322; αR = 1/(1 + 3,752) = 0,2104.
    Com 2 ø6,3 e La = 60 cm: Rsec = 0,75 · 0,62345e-4 · 210e6 · 0,7225/0,7575 = 9 366; αR = 1/(1 + 17,90) = 0,0529."""
    d = replace(ADR, b=0.40, h=0.90, n_dentro=2, phi_dentro=10.0, msd_rig=20.0)
    assert lv.calcular(d).alfa_r == pytest.approx(0.2104, abs=2e-4)
    r = lv.calcular(replace(d, phi_dentro=6.3, la=0.60))
    assert r.alfa_r == pytest.approx(0.0529, abs=2e-4) and r.classe == lv.ARTICULADA and r.fator == 0.0


def test_barras_fora_do_pilar_entram_na_area_e_no_diametro():
    """2 ø20 dentro + 2 ø16 fora: As = 6,2832 + 4,0212 = 10,304 cm²; φ = (6,2832 · 20 + 4,0212 · 16)/10,304 = 18,439 mm."""
    r = lv.calcular(replace(ADR, n_dentro=2, n_fora=2, phi_fora=16.0))
    assert (r.area, r.phi_eq) == (pytest.approx(10.304, abs=1e-3), pytest.approx(18.439, abs=1e-3))
    assert not r.avisos
    pouca = lv.calcular(replace(ADR, n_dentro=2, n_fora=4))
    assert any("50 %" in a for a in pouca.avisos)


def test_momento_pela_carga_e_momento_que_falta():
    """qd = 30 kN/m em Lef = 7,70 m: 30 · 59,29/12 = 148,2 kN·m. O momento dado prevalece."""
    assert lv.calcular(replace(ADR, msd_rig=0.0, qd=30.0)).momento == pytest.approx(148.225)
    assert lv.calcular(replace(ADR, qd=30.0)).momento == 200.0
    sem = lv.calcular(replace(ADR, msd_rig=0.0))
    assert not sem.verificada and not sem.ok and any("não verificada" in a for a in sem.avisos)


@pytest.mark.parametrize("troca, trecho", (
    ({"n_dentro": 0}, "atravess"), ({"d_linha": 0.60}, "altura útil"), ({"lef": 0.0}, "vão"), ({"tipologia": 9}, "tipologia"),
    ({"la": -0.1}, "La"), ({"fck": 0.0}, "fck")))
def test_dados_que_nao_valem(troca, trecho):
    with pytest.raises(ValueError, match=trecho):
        lv.calcular(replace(ADR, **troca))


def test_ida_e_volta_dos_dados_guardados():
    d = replace(ADR, n_fora=2, inercia=6.1e-3)
    assert lv.de_dicionario(lv.para_dicionario(d)) == d
    assert lv.de_dicionario({**lv.para_dicionario(d), "campo_de_outra_versao": 1}) == d
    assert lv.calcular(d).ei_sec == pytest.approx(0.5 * 35417.5e3 * 6.1e-3, rel=1e-5)
