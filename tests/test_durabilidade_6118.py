"""C.6: cobrimento nominal e classe mínima (NBR 6118 tabelas 7.1 e 7.2, 7.4.7.4).

Oráculo: os números das tabelas 7.1 e 7.2 (Δc = 10 mm), iguais na 2014 e na 2023, escritos aqui à
parte do código. Conferidos no texto da NBR 6118:2023 em 07/11/2026 (DUVIDAS D-02).
"""
import pytest

from estructo.normas.durabilidade_6118 import classe_minima, cobrimento_nominal

N = "NBR 6118:2014 (só validação)"


@pytest.mark.parametrize("caa,laje,viga,solo", [
    ("I", 20, 25, 30), ("II", 25, 30, 30), ("III", 35, 40, 40), ("IV", 45, 50, 50),
])
def test_cobrimento_concreto_armado(caa, laje, viga, solo):
    assert cobrimento_nominal(caa, "laje", N).valor == laje
    assert cobrimento_nominal(caa, "viga/pilar", N).valor == viga
    assert cobrimento_nominal(caa, "em contato com o solo", N).valor == solo


@pytest.mark.parametrize("caa,laje,viga", [("I", 25, 30), ("II", 30, 35), ("III", 40, 45), ("IV", 50, 55)])
def test_cobrimento_protendido(caa, laje, viga):
    assert cobrimento_nominal(caa, "laje", N, protendido=True).valor == laje
    assert cobrimento_nominal(caa, "viga/pilar", N, protendido=True).valor == viga


def test_controle_rigoroso_reduz_5mm():
    c = cobrimento_nominal("II", "viga/pilar", N, controle_rigoroso=True)
    assert c.valor == 25 and "7.4.7.4" in c.origem


def test_origem_no_perfil_padrao_cita_a_2023():
    # D-02 resolvida (07/11/2026): tabela 7.2 da NBR 6118:2023 com os mesmos números da 2014
    c = cobrimento_nominal("II", "laje", "NBR 6118:2023 + Emenda 2026")
    assert (c.valor, c.origem) == (25.0, "NBR 6118:2023 tabela 7.2")


def test_controle_rigoroso_nao_reduz_no_perfil_2023():
    # NBR 6118:2023 7.4.7.4: Δc = 5 mm só para estruturas projetadas pela NBR 9062 (pré-moldados).
    # CAA II, viga/pilar, concreto armado: 30 mm (tabela 7.2), sem redução.
    c = cobrimento_nominal("II", "viga/pilar", "NBR 6118:2023 + Emenda 2026", controle_rigoroso=True)
    assert c.valor == 30.0 and "NBR 9062" in c.origem


@pytest.mark.parametrize("caa,ca,cp", [("I", 20, 25), ("II", 25, 30), ("III", 30, 35), ("IV", 40, 40)])
def test_classe_minima(caa, ca, cp):
    assert classe_minima(caa) == ca and classe_minima(caa, protendido=True) == cp


def test_entrada_invalida():
    with pytest.raises(ValueError):
        cobrimento_nominal("V", "laje", N)
    with pytest.raises(ValueError):
        cobrimento_nominal("I", "parede", N)


@pytest.mark.parametrize("caa,cp,rigoroso,esperado", [
    # nota da tabela 7.2: ≥ 45 mm no pilar junto à fundação; acima disso vale a linha viga/pilar
    ("I", False, False, 45), ("II", False, True, 45), ("III", False, False, 45), ("IV", False, False, 50),
    ("IV", True, False, 55),
])
def test_pilar_junto_a_fundacao_minimo_45(caa, cp, rigoroso, esperado):
    c = cobrimento_nominal(caa, "pilar junto à fundação", "NBR 6118:2014 (só validação)", cp, rigoroso)
    assert c.valor == esperado and "D-11" in c.origem
