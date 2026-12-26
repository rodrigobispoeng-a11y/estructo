"""TR.5b (D-1451): a treliça colabora no cortante da nervura onde V > VRd1, pela «Tolerância da LN» do TQS
(LJT_PERCEMAXLNCIS). Oráculo à mão, passo a passo (NBR 6118:2023 19.4.2 e 17.4.2.2, modelo I; NBR 14862)."""
import math

import pytest

from estructo.lajes import trelicada as tl

TR = tl.trelica_do_nome("TR12645")          # altura 12 cm, superior φ6, diagonal φ4,2, inferior φ5
SEC = tl.SecaoVigota(bw=0.09, bw_inferior=0.09, h=0.16, hf=0.04, bf=0.49, intereixo=0.49, area_por_metro=0.0)
COB = 0.025


def test_fywd_da_laje_interpolado_entre_15_e_35_cm():
    assert tl.fywd_laje(0.12) == pytest.approx(250.0)
    assert tl.fywd_laje(0.16) == pytest.approx(250.0 + 185.0 * 0.01 / 0.20)      # 259,25 MPa
    assert tl.fywd_laje(0.40) == pytest.approx(435.0)


def test_area_das_diagonais_projetada_no_plano_da_vigota():
    # diagonal: meio passo 0,10 m, meia base 0,04 m, altura entre eixos 0,12 − (0,006 + 0,005)/2 = 0,1145 m
    l_plano = math.sqrt(0.10 ** 2 + 0.1145 ** 2)                      # 0,15202
    l_total = math.sqrt(0.10 ** 2 + 0.04 ** 2 + 0.1145 ** 2)          # 0,15720
    a = math.pi * 0.0042 ** 2 / 4                                     # 1,3854e-5 m²
    asw_s, alfa = tl.asw_trelica(TR)
    assert asw_s == pytest.approx(2 * a * (l_plano / l_total) / 0.20, rel=1e-9)    # 1,3398e-4 m²/m
    assert alfa == pytest.approx(math.degrees(math.atan(0.1145 / 0.10)))          # 48,87°


def test_vrd3_e_vrd2_da_nervura_com_a_trelica():
    d = 0.16 - (0.025 + 0.0025)                                       # 0,1325 m
    fctm = 0.3 * 25 ** (2 / 3)                                        # 2,565 MPa (8.2.5)
    vc = 0.6 * (0.7 * fctm / 1.4) * 1000 * 0.09 * d                   # 9,18 kN
    asw_s = 1.33983e-4
    a = math.atan(0.1145 / 0.10)
    vsw = asw_s * 0.9 * d * 259.25e3 * (math.sin(a) + math.cos(a))    # 5,86 kN
    vrd2 = 0.27 * (1 - 25 / 250) * (25 / 1.4) * 1000 * 0.09 * d       # 51,7 kN
    vrd3, v2 = tl.vrd_com_trelica(SEC, TR, d, 25.0)
    assert vrd3 == pytest.approx(vc + vsw, rel=1e-4)
    assert v2 == pytest.approx(vrd2, rel=1e-9)


def test_banzo_superior_conforme_o_sinal_do_momento():
    # profundidade do eixo do banzo superior: 0,16 − (0,025 + 0,0025) − 0,1145 = 0,018 m
    assert tl.trelica_colabora(SEC, TR, COB, 5.0, x_ln=0.010, tol_ln=0.10)        # 0,018 ≤ 0,010 + 0,016
    assert not tl.trelica_colabora(SEC, TR, COB, 5.0, x_ln=0.010, tol_ln=0.0)     # 0,018 > 0,010
    assert tl.trelica_colabora(SEC, TR, COB, -5.0, x_ln=0.0, tol_ln=0.0)          # 0,018 ≤ 0,025 + 0,003 + 0,001
    alta = tl.SecaoVigota(0.09, 0.09, 0.20, 0.08, 0.49, 0.49, 0.0)                # capa de 8 cm: banzo a 5,8 cm
    assert not tl.trelica_colabora(alta, TR, COB, -5.0, x_ln=0.0, tol_ln=0.5)


def test_vigota_com_v_acima_de_vrd1_passa_com_a_trelica_so_com_o_criterio():
    sem = tl.dimensionar_vigota(5.0, 14.0, SEC, TR, 25.0, COB, m_no_v=-3.0)
    com = tl.dimensionar_vigota(5.0, 14.0, SEC, TR, 25.0, COB, m_no_v=-3.0, tolerancia_ln=0.10)
    assert sem.v > sem.vrd1 and not sem.ok and sem.avisos
    vrd3, _ = tl.vrd_com_trelica(SEC, TR, 0.1325, 25.0)
    assert com.vrd_trelica == pytest.approx(vrd3) and com.ok and not com.avisos
    acima = tl.dimensionar_vigota(5.0, vrd3 + 1.0, SEC, TR, 25.0, COB, m_no_v=-3.0, tolerancia_ln=0.10)
    assert not acima.ok and acima.avisos
