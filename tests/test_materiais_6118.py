"""C.4: propriedades de materiais (NBR 6118:2014 8.2 e 8.3), oráculos calculados à mão."""
import math

import pytest

from estructo.normas import materiais_6118 as m

N14 = "NBR 6118:2014 (só validação)"   # oráculos abaixo sem perfil explícito: expressões da 2014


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
    assert m.resistencia_tracao_media(30.0, N14) == pytest.approx(2.896, abs=0.001)
    # C70: 2,12 × ln(1 + 0,11 × 70) = 2,12 × ln(8,7) = 2,12 × 2,163323 = 4,586 MPa
    assert m.resistencia_tracao_media(70.0, N14) == pytest.approx(4.586, abs=0.001)


def test_origem_identifica_edicao_e_duvida():
    valores = {v.nome: v for v in m.propriedades_concreto(30.0, m.AGREGADO_PADRAO, "NBR 6118:2023 + Emenda 2026")}
    # D-01 resolvida (07/11/2026): a origem cita a edição do perfil
    assert valores["Ecs"].origem.startswith("NBR 6118:2023 8.2.8")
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
    assert m.resistencia_tracao_media(50.0, N14) == pytest.approx(4.071626, abs=1e-5)
    assert m.resistencia_tracao_media(55.0, N14) == pytest.approx(4.140418, abs=1e-5)


@pytest.mark.parametrize("fck,indefinido", [(50.0, False), (50.5, True), (52.0, True), (55.0, False)])
def test_faixa_entre_c50_e_c55_rejeitada_no_perfil_2014(fck, indefinido):
    # NBR 6118:2014 8.2.5 e 8.2.8: expressões "até C50" e "C55 a C90" (DUVIDAS D-03)
    from estructo.modelo import Material, Projeto, validar
    n14 = "NBR 6118:2014 (só validação)"
    erros = [p for p in validar(Projeto(norma=n14, materiais=[Material("C", "concreto", fck)])) if "D-03" in p.mensagem]
    assert bool(erros) is indefinido
    assert m.fck_em_faixa_indefinida(fck, n14) is indefinido


@pytest.mark.parametrize("fck", [50.5, 52.0, 54.9])
def test_perfil_2023_nao_tem_faixa_indefinida(fck):
    # NBR 6118:2023 8.2.5 e 8.2.8: faixas "fck ≤ 50 MPa" e "fck > 50 MPa", sem intervalo (D-03 resolvida)
    from estructo.modelo import Material, Projeto, validar
    erros = [p for p in validar(Projeto(materiais=[Material("C", "concreto", fck)])) if "D-03" in p.mensagem]
    assert not erros and not m.fck_em_faixa_indefinida(fck, "NBR 6118:2023 + Emenda 2026")


def test_fctm_acima_de_c50_na_2023():
    # NBR 6118:2023 8.2.5, fck > 50 MPa: fct,m = 2,12 · ln[1 + 0,1 · (fck + 8)]
    # C60: 2,12 × ln(1 + 6,8) = 2,12 × ln(7,8) = 2,12 × 2,0541237 = 4,354742 MPa
    # C52: 2,12 × ln(1 + 6,0) = 2,12 × ln(7,0) = 2,12 × 1,9459101 = 4,125329 MPa
    # NBR 6118:2014 para o C60: 2,12 × ln(1 + 6,6) = 2,12 × 2,0281482 = 4,299674 MPa
    n23 = "NBR 6118:2023 + Emenda 2026"
    assert math.log(7.8) == pytest.approx(2.0541237, abs=1e-7)
    assert m.resistencia_tracao_media(60.0, n23) == pytest.approx(4.354742, abs=1e-5)
    assert m.resistencia_tracao_media(52.0, n23) == pytest.approx(4.125329, abs=1e-5)
    assert m.resistencia_tracao_media(60.0, "NBR 6118:2014 (só validação)") == pytest.approx(4.299674, abs=1e-5)
    # até C50 as duas edições coincidem: C30 = 2,896 MPa
    assert m.resistencia_tracao_media(30.0, n23) == pytest.approx(2.896, abs=0.001)
    v = {x.nome: x for x in m.propriedades_concreto(60.0, "granito ou gnaisse", n23)}
    assert v["fct,m"].valor == pytest.approx(4.354742, abs=1e-5)
    assert v["fctk,inf"].valor == pytest.approx(0.7 * 4.354742, abs=1e-5)
    assert v["fct,m"].origem.startswith("NBR 6118:2023 8.2.5")


def test_eci_marcado_como_referencia_com_ecs_do_usuario():
    v = {x.nome: x.origem for x in m.propriedades_concreto(30.0, "granito ou gnaisse", "NBR 6118:2014", 28000.0)}
    assert "só referência" in v["Eci"]
