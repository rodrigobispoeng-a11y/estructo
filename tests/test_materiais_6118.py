"""C.4: propriedades de materiais (NBR 6118:2014 8.2 e 8.3), oráculos calculados à mão."""
import math

import pytest

from estructo.normas import materiais_6118 as m


def test_eci_c30_granito():
    # Eci = 1,0 × 5600 × √30 = 5600 × 5,477226 = 30672,46 MPa
    assert m.modulo_tangente_inicial(30.0) == pytest.approx(30672.46, abs=0.01)


def test_ecs_c30_granito():
    # αi = 0,8 + 0,2 × 30/80 = 0,875;  Ecs = 0,875 × 30672,46 = 26838,40 MPa
    assert m.alfa_i(30.0) == pytest.approx(0.875)
    assert m.modulo_secante(30.0) == pytest.approx(26838.40, abs=0.01)


def test_eci_c25_basalto():
    # Eci = 1,2 × 5600 × √25 = 1,2 × 5600 × 5 = 33600 MPa
    assert m.modulo_tangente_inicial(25.0, "basalto ou diabásio") == pytest.approx(33600.0)


def test_eci_c60_granito_grupo_ii():
    # Eci = 21500 × (60/10 + 1,25)^(1/3) = 21500 × 7,25^(1/3) = 21500 × 1,935438 = 41611,9 MPa
    assert 7.25 ** (1 / 3) == pytest.approx(1.935438, abs=1e-6)
    assert m.modulo_tangente_inicial(60.0) == pytest.approx(41611.9, abs=0.1)
    # αi = 0,8 + 0,2 × 60/80 = 0,95
    assert m.modulo_secante(60.0) == pytest.approx(0.95 * 41611.9, abs=0.1)


def test_alfa_i_limitado_a_1():
    # 0,8 + 0,2 × 90/80 = 1,025 → limitado a 1,0
    assert m.alfa_i(90.0) == 1.0


def test_fctm():
    # C30: 0,3 × 30^(2/3) = 0,3 × 9,654894 = 2,896 MPa
    assert m.resistencia_tracao_media(30.0) == pytest.approx(2.896, abs=0.001)
    # C70: 2,12 × ln(1 + 0,11 × 70) = 2,12 × ln(8,7) = 2,12 × 2,163323 = 4,586 MPa
    assert m.resistencia_tracao_media(70.0) == pytest.approx(4.586, abs=0.001)


def test_origem_identifica_edicao_e_duvida():
    valores = {v.nome: v for v in m.propriedades_concreto(30.0, m.AGREGADO_PADRAO, "NBR 6118:2026")}
    assert valores["Ecs"].origem.startswith("NBR 6118:2014 8.2.8")
    assert "DUVIDAS D-01" in valores["Ecs"].origem
    v14 = {v.nome: v for v in m.propriedades_concreto(30.0, m.AGREGADO_PADRAO, "NBR 6118:2014 (só validação)")}
    assert v14["Ecs"].origem == "NBR 6118:2014 8.2.8"


def test_modulo_do_usuario_fica_identificado():
    valores = {v.nome: v for v in m.propriedades_concreto(30.0, m.AGREGADO_PADRAO, "NBR 6118:2026", 28000.0)}
    assert valores["Ecs"].valor == 28000.0 and "usuário" in valores["Ecs"].origem
    aco = {v.nome: v for v in m.propriedades_aco_passivo(500.0, "NBR 6118:2026")}
    assert aco["Es"].valor == 210000.0 and "8.3.5" in aco["Es"].origem
