"""Medição na vista 3D (pedidos de 10/11/2026). Oráculos à mão."""
import math

import pytest

from estructo.geometria import medicao3d as md


def test_pe_da_perpendicular_na_face():
    # face de laje no plano z = 3,24 (normal para cima); ponto (1; 2; 0): pé em (1; 2; 3,24), distância 3,24 m
    assert md.pe_no_plano((1.0, 2.0, 0.0), (5.0, 5.0, 3.24), (0.0, 0.0, 1.0)) == pytest.approx((1.0, 2.0, 3.24))
    # plano x + y = 2 (normal (1; 1; 0)); da origem: pé (1; 1; 0), distância √2
    assert md.pe_no_plano((0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (1.0, 1.0, 0.0)) == pytest.approx((1.0, 1.0, 0.0))


def test_distancia_em_cm_com_componentes():
    m = md.Medicao("Distância", ((1.0, 2.0, 0.0), (1.0, 2.0, 3.24)), perpendicular=True)
    assert m.valor()["distancia"] == pytest.approx(3.24) and m.texto() == "324,0 cm ⟂"
    m = md.Medicao("Distância", ((0.0, 0.0, 0.0), (3.0, 4.0, 12.0)))       # √(9 + 16 + 144) = 13
    assert m.valor() == pytest.approx({"distancia": 13.0, "dx": 3.0, "dy": 4.0, "dz": 12.0})
    assert m.posicao_do_texto() == pytest.approx((1.5, 2.0, 6.0))


def test_ponto_unico_em_cm():
    m = md.Medicao("Ponto único", ((25.228, 8.725, 59.35),))
    assert m.texto() == "X 2522,8 cm | Y 872,5 cm | Z 5935,0 cm"


def test_angulo_entre_duas_retas():
    assert md.angulo_graus((0, 0, 0), (1, 0, 0), (0, 1, 0)) == pytest.approx(90.0)
    # (1; 0) e (1; 1): 45°
    m = md.Medicao("Ângulo", ((0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (1.0, 1.0, 0.0)))
    assert m.valor()["angulo"] == pytest.approx(45.0) and m.texto() == "45,00°"
    with pytest.raises(ValueError):
        md.angulo_graus((0, 0, 0), (0, 0, 0), (1, 0, 0))


def test_inclinacao_negativa_quando_desce():
    # rampa: desce 1,15 m em 5 m de horizontal (3; 4): −23 %; ângulo atan(−0,23) = −12,95°
    m = md.Medicao("Inclinação", ((0.0, 0.0, 1.15), (3.0, 4.0, 0.0)))
    v = m.valor()
    assert v["porcentagem"] == pytest.approx(-23.0) and v["graus"] == pytest.approx(math.degrees(math.atan(-0.23)))
    assert m.texto() == "-23,0 % (-13,0°)"
    assert md.Medicao("Inclinação", ((1.0, 1.0, 0.0), (1.0, 1.0, 3.0))).texto() == "vertical"
