"""C.6: cobrimento nominal e classe mínima (NBR 6118:2014 tabelas 7.1 e 7.2, 7.4.7.4).

Oráculo: os números das tabelas 7.1 e 7.2 da NBR 6118:2014 (Δc = 10 mm), escritos aqui à parte
do código. Conferência humana da transcrição: pendente (E.4 / DUVIDAS D-02).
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


def test_origem_no_perfil_2026_aponta_duvida():
    assert "DUVIDAS D-02" in cobrimento_nominal("II", "laje", "NBR 6118:2026").origem


@pytest.mark.parametrize("caa,ca,cp", [("I", 20, 25), ("II", 25, 30), ("III", 30, 35), ("IV", 40, 40)])
def test_classe_minima(caa, ca, cp):
    assert classe_minima(caa) == ca and classe_minima(caa, protendido=True) == cp


def test_entrada_invalida():
    with pytest.raises(ValueError):
        cobrimento_nominal("V", "laje", N)
    with pytest.raises(ValueError):
        cobrimento_nominal("I", "parede", N)


@pytest.mark.parametrize("caa,esperado", [("I", 25), ("II", 30), ("III", 40), ("IV", 50)])
def test_protendido_em_contato_com_solo_com_controle_rigoroso_mantem_hipotese(caa, esperado):
    # Oráculo manual (NBR 6118:2014 tabela 7.2, Δc = 10 mm; 7.4.7.4 com Δc = 5 mm):
    #   contato com o solo (CA): I 30, II 30, III 40, IV 50
    #   viga/pilar protendido:   I 30, II 35, III 45, IV 55
    #   hipótese conservadora D-02: max -> I 30, II 35, III 45, IV 55
    #   controle rigoroso: - 5 mm  -> I 25, II 30, III 40, IV 50
    c = cobrimento_nominal(caa, "em contato com o solo", N, protendido=True, controle_rigoroso=True)
    assert c.valor == esperado
    assert "hipótese conservadora" in c.origem and "7.4.7.4" in c.origem


def test_protendido_em_contato_com_solo_sem_controle_mantem_hipotese():
    c = cobrimento_nominal("II", "em contato com o solo", N, protendido=True)
    assert c.valor == 35 and "hipótese conservadora" in c.origem and "7.4.7.4" not in c.origem
