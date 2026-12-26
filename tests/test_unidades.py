"""ADR-0001: conversões de unidade, com oráculos calculados à mão."""
import math

import pytest

from estructo import unidades as u


def test_tf_para_kn():
    # 1 tf = 1000 kg × 9,80665 m/s² = 9806,65 N = 9,80665 kN
    assert u.para_interna(1.0, "forca", "tf") == pytest.approx(9.80665)
    assert u.de_interna(98.0665, "forca", "tf") == pytest.approx(10.0)


def test_momento_tfm_para_knm():
    # 12,5 tf·m × 9,80665 = 122,583125 kN·m
    assert u.para_interna(12.5, "momento", "tf·m") == pytest.approx(122.583125)


def test_pressao():
    # 1 tf/m² = 9,80665 kPa; 1 kgf/cm² = 9,80665 N / 1e-4 m² = 98066,5 Pa = 98,0665 kPa
    assert u.para_interna(1.0, "pressao", "tf/m²") == pytest.approx(9.80665)
    assert u.para_interna(1.0, "pressao", "kgf/cm²") == pytest.approx(98.0665)


def test_resistencia():
    # 300 kgf/cm² = 300 × 0,0980665 MPa = 29,41995 MPa; 3 kN/cm² = 30 MPa
    assert u.para_interna(300.0, "resistencia", "kgf/cm²") == pytest.approx(29.41995)
    assert u.para_interna(3.0, "resistencia", "kN/cm²") == pytest.approx(30.0)


def test_comprimentos():
    assert u.para_interna(20.0, "dimensao_secao", "cm") == pytest.approx(0.20)
    assert u.para_interna(2.5, "comprimento_armadura", "cm") == pytest.approx(25.0)


def test_angulo():
    assert u.para_interna(180.0, "angulo", "°") == pytest.approx(math.pi)


@pytest.mark.parametrize("nome", list(u.GRANDEZAS))
def test_ida_e_volta_em_todas_as_unidades(nome):
    for unidade in u.GRANDEZAS[nome].fatores:
        assert u.de_interna(u.para_interna(3.7, nome, unidade), nome, unidade) == pytest.approx(3.7)


def test_perfis_cobrem_todas_as_grandezas():
    for perfil in u.PERFIS.values():
        assert set(perfil) == set(u.GRANDEZAS)
        for nome, unidade in perfil.items():
            u.grandeza(nome).fator(unidade)


def test_perfil_padrao_e_tqs_em_tf():
    assert u.unidade_de_apresentacao("forca") == "tf"
    assert u.unidade_de_apresentacao("forca", "SI") == "kN"


def test_unidade_errada_falha_alto():
    with pytest.raises(ValueError):
        u.para_interna(1.0, "forca", "MPa")
    with pytest.raises(ValueError):
        u.grandeza("velocidade")


@pytest.mark.parametrize("texto,valor", [
    ("20", 20.0), ("2,5", 2.5), ("-0,75", -0.75), ("1.234,5", 1234.5), ("30.672,0", 30672.0),
    ("1.234.567", 1234567.0), ("2.5", 2.5), ("0.125", 0.125), (" 12 ", 12.0), ("1 234,5", 1234.5),
])
def test_ler_numero_brasileiro(texto, valor):
    assert u.ler_numero(texto) == pytest.approx(valor)


@pytest.mark.parametrize("texto", ["", "abc", "1,2,3", "nan", "inf", "1_000", "1,234.5", "12.34,5", "1e3"])
def test_ler_numero_invalido(texto):
    with pytest.raises(ValueError):
        u.ler_numero(texto)


def test_formatar_numero():
    assert u.formatar_numero(30672.0, 0) == "30.672"
    assert u.formatar_numero(-1234.5, 2) == "-1.234,50"


@pytest.mark.parametrize("texto", ["1.500", "30.672", "-2.500"])
def test_ler_numero_ambiguo_e_recusado(texto):
    # "1.500" pode ser 1,5 (ponto decimal, hábito do TQS) ou 1500 (milhar brasileiro): erro de 1000×
    with pytest.raises(u.NumeroAmbiguo, match="ambíguo"):
        u.ler_numero(texto)


def test_coordenada_do_modelador_em_cm_por_padrao():
    """Pedido de 10/11/2026 00h15: distâncias digitadas e coordenadas do modelador em cm (interno em m).
    Oráculo dimensional: 150 cm = 1,5 m; 1,5 m = 150 cm."""
    from estructo import unidades as un
    assert un.PERFIS["TQS"]["coordenada"] == "cm" and un.PERFIS["SI"]["coordenada"] == "cm"
    assert un.para_interna(150.0, "coordenada", "cm") == pytest.approx(1.5)
    assert un.de_interna(1.5, "coordenada", "cm") == pytest.approx(150.0)
