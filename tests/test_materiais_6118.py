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
    valores = {v.nome: v for v in m.propriedades_concreto(30.0, m.AGREGADO_PADRAO, "NBR 6118:2023 + Emenda 2026")}
    assert valores["Ecs"].origem.startswith("NBR 6118:2014 8.2.8")
    assert "DUVIDAS D-01" in valores["Ecs"].origem
    v14 = {v.nome: v for v in m.propriedades_concreto(30.0, m.AGREGADO_PADRAO, "NBR 6118:2014 (só validação)")}
    assert v14["Ecs"].origem == "NBR 6118:2014 8.2.8"


def test_modulo_do_usuario_fica_identificado():
    valores = {v.nome: v for v in m.propriedades_concreto(30.0, m.AGREGADO_PADRAO, "NBR 6118:2023 + Emenda 2026", 28000.0)}
    assert valores["Ecs"].valor == 28000.0 and "usuário" in valores["Ecs"].origem
    aco = {v.nome: v for v in m.propriedades_aco_passivo(500.0, "NBR 6118:2023 + Emenda 2026")}
    assert aco["Es"].valor == 210000.0 and "8.3.5" in aco["Es"].origem


def test_fctk_inf_e_sup_c30():
    # 8.2.5: fctk,inf = 0,7 · fct,m e fctk,sup = 1,3 · fct,m
    # C30: fct,m = 0,3 × 9,654894 = 2,896468 → inf = 2,027528; sup = 3,765409 MPa
    v = {x.nome: x.valor for x in m.propriedades_concreto(30.0, "granito ou gnaisse", "NBR 6118:2014")}
    assert v["fctk,inf"] == pytest.approx(2.027528, abs=1e-5)
    assert v["fctk,sup"] == pytest.approx(3.765409, abs=1e-5)


def test_fronteira_c50_c55():
    # C50 (grupo I): Eci = 5600 × √50 = 5600 × 7,0710678 = 39.597,98 MPa
    # C55 (grupo II): Eci = 21.500 × (5,5 + 1,25)^(1/3) = 21.500 × 1,8898816 = 40.632,45 MPa
    # fct,m C50 = 0,3 × 50^(2/3) = 0,3 × 13,572088 = 4,071626
    # fct,m C55 = 2,12 × ln(7,05) = 2,12 × 1,9530276 = 4,140418
    assert m.modulo_tangente_inicial(50.0) == pytest.approx(39597.98, abs=0.01)
    assert m.modulo_tangente_inicial(55.0) == pytest.approx(40632.45, abs=0.05)
    assert m.resistencia_tracao_media(50.0) == pytest.approx(4.071626, abs=1e-5)
    assert m.resistencia_tracao_media(55.0) == pytest.approx(4.140418, abs=1e-5)


@pytest.mark.parametrize("fck,indefinido", [(50.0, False), (50.5, True), (52.0, True), (55.0, False)])
def test_faixa_entre_c50_e_c55_rejeitada(fck, indefinido):
    from estructo.modelo import Material, Projeto, validar
    erros = [p for p in validar(Projeto(materiais=[Material("C", "concreto", fck)])) if "D-03" in p.mensagem]
    assert bool(erros) is indefinido
    assert m.fck_em_faixa_indefinida(fck) is indefinido


def test_eci_marcado_como_referencia_com_ecs_do_usuario():
    v = {x.nome: x.origem for x in m.propriedades_concreto(30.0, "granito ou gnaisse", "NBR 6118:2014", 28000.0)}
    assert "só referência" in v["Eci"]
