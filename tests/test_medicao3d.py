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
    assert m.valor()["distancia"] == pytest.approx(3.24) and m.texto() == "324,0 cm (perp.)"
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


# --- J.21 (pedido de 11/11/2026 22h28): captura na distância, priorizando a medida ortogonal ----------------------

def test_vertice_ate_vertice_livre():
    q, como = md.segundo_ponto_distancia((0, 0, 0), "vertice", (3.0, 4.0, 12.0), "vertice", (0, 0, 1))
    assert q == pytest.approx((3.0, 4.0, 12.0)) and como == "vertice"


def test_vertice_ate_face_e_o_pe_da_perpendicular():
    # vértice (1; 2; 0) e a face do plano x + y = 5 (normal (1; 1; 0)) clicada em (2; 3; 7): o pé é
    # p − ((p − a)·n/|n|²)·n = (1; 2; 0) − ((−1 − 1)/2)·(1; 1; 0) = (2; 3; 0)
    q, como = md.segundo_ponto_distancia((1, 2, 0), "vertice", (2.0, 3.0, 7.0), "face", (1, 1, 0))
    assert q == pytest.approx((2.0, 3.0, 0.0)) and como == "perpendicular"


def test_face_ate_face_ao_longo_do_eixo():
    # face de cima da laje (ponto (1; 2; 3,00)) até a face de baixo da laje de cima, levemente inclinada:
    # plano por (8; 9; 6,00) com normal (0; 0,1; −1) (5,7° do Z). Ao longo do Z a partir de (1; 2; 3):
    # t = ((a − p)·n)/(e·n) = (0·7 + 0,1·7 − 1·3)/(−1) = 2,3 → (1; 2; 5,30); 230,0 cm (eixo Z).
    q, como = md.segundo_ponto_distancia((1, 2, 3), "face", (8.0, 9.0, 6.0), "face", (0.0, 0.1, -1.0))
    assert q == pytest.approx((1.0, 2.0, 5.3)) and como == "ortogonal Z"
    m = md.Medicao("Distância", ((1.0, 2.0, 3.0), q), True, como)
    assert m.texto() == "230,0 cm (eixo Z)"
    # face de pilar (normal −X) até a face do pilar vizinho em x = 6,5: só o X muda
    q, como = md.segundo_ponto_distancia((2, 1, 1.5), "face", (6.5, 3.0, 0.2), "face", (-1.0, 0.0, 0.0))
    assert q == pytest.approx((6.5, 1.0, 1.5)) and como == "ortogonal X"


def test_face_ate_face_inclinada_cai_na_perpendicular():
    # normal (1; 1; 0): 45° de X e de Y, além dos 30° → pé da perpendicular, como no vértice
    q, como = md.segundo_ponto_distancia((1, 2, 0), "face", (2.0, 3.0, 7.0), "face", (1, 1, 0))
    assert q == pytest.approx((2.0, 3.0, 0.0)) and como == "perpendicular"


def test_shift_ou_sem_face_e_ponto_livre():
    assert md.segundo_ponto_distancia((0, 0, 0), "face", (1.0, 2.0, 3.0), "face", (0, 0, 1), livre=True) == \
        ((1.0, 2.0, 3.0), "livre")
    assert md.segundo_ponto_distancia((0, 0, 0), "face", (1.0, 2.0, 3.0), "livre", None)[1] == "livre"


def test_eixo_da_normal_no_limite_de_30_graus():
    assert md.eixo_da_normal((0.0, math.sin(math.radians(29.0)), math.cos(math.radians(29.0)))) == "Z"
    assert md.eixo_da_normal((0.0, math.sin(math.radians(31.0)), math.cos(math.radians(31.0)))) is None
    assert md.eixo_da_normal((0.0, -1.0, 0.0)) == "Y"


def test_unidade_da_medicao_configuravel_cm_por_padrao():
    # pedido de 27/11/2026: m, cm ou mm nas unidades do projeto, cm por padrão; casas que dão o milímetro
    from estructo import unidades as un
    from estructo.geometria.medicao3d import Medicao
    m = Medicao("Distância", ((0.0, 0.0, 0.0), (17.477, 0.0, 0.0)))
    try:
        assert un.unidade_de_apresentacao("medicao") == "cm"
        assert m.texto() == "1747,7 cm"
        for unidade, esperado in (("mm", "17477 mm"), ("m", "17,477 m")):
            un.definir_apresentacao(un.tabela_de_unidades("TQS", {"medicao": unidade}))
            assert m.texto() == esperado
        un.definir_apresentacao(un.tabela_de_unidades("TQS", {"medicao": "mm"}), {"medicao": 1})
        assert m.texto() == "17477,0 mm"                           # casas escolhidas no projeto valem
    finally:
        un.definir_apresentacao()
