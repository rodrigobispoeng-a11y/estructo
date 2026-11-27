"""Pé-direito até o pavimento de BAIXO, como no TQS (pedido do Eng. Rodrigo, 26/11/2026).

A planta de fôrmas é uma vista inferior: o pé-direito do térreo é a distância da fundação ao térreo e o da fundação, que
não tem pavimento abaixo, é zero. Projetos gravados antes (campo `altura`, até o pavimento de cima) abrem convertidos.
Oráculos por cálculo manual, nas docstrings.
"""
import pytest

from estructo.modelo import (Edificio, Obra, Pavimento, Projeto, converter_altura_antiga, garantir_fundacao,
                             pes_direitos_de_alturas)
from estructo.modelo import elementos as el
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario


def _antigo():
    """Edifício no formato antigo (altura até o de cima): Fundação −1,00 (1,00), Térreo 0,00 (3,00), Tipo 3,00
    (2,88 × 8), Cobertura 26,04 (3,00)."""
    return [{"nome": "Fundação", "cota": -1.0, "altura": 1.0, "tipo": "Fundação", "repeticoes": 1},
            {"nome": "Térreo", "cota": 0.0, "altura": 3.0, "tipo": "Térreo", "repeticoes": 1},
            {"nome": "Tipo", "cota": 3.0, "altura": 2.88, "tipo": "Tipo", "repeticoes": 8},
            {"nome": "Cobertura", "cota": 26.04, "altura": 3.0, "tipo": "Cobertura", "repeticoes": 1}]


def test_conversao_do_formato_antigo():
    """Cálculo manual: Fundação, a mais baixa → 0; Térreo: 0,00 − (−1,00) = 1,00; Tipo (repete): a distância entre as
    repetições, 2,88; Cobertura: 26,04 − (3,00 + 7 × 2,88 = 23,16) = 2,88."""
    novos = converter_altura_antiga(_antigo())
    assert [p["pe_direito"] for p in novos] == pytest.approx([0.0, 1.0, 2.88, 2.88])
    assert all("altura" not in p for p in novos)
    assert converter_altura_antiga(novos) is novos                  # já convertido: fica como está
    assert pes_direitos_de_alturas([0.0, 3.0], [3.0, 2.0], [1, 1]) == [0.0, 3.0]


def test_projeto_antigo_abre_convertido():
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[Edificio("Torre", pavimentos=[Pavimento("T", 0.0, 0.0)])])
    dados = para_dicionario(proj)
    dados["projeto"]["edificios"][0]["pavimentos"] = _antigo()
    e = de_dicionario(dados).edificios[0]
    assert [p.nome for p in e.pavimentos] == ["Fundação", "Térreo", "Tipo", "Cobertura"]
    assert [p.pe_direito for p in e.pavimentos] == pytest.approx([0.0, 1.0, 2.88, 2.88])
    inst = e.instancias()
    # cada ocorrência: o lance do pilar sobe até a de cima (pelas cotas) e o pé-direito vai até a de baixo
    assert inst[0].altura == pytest.approx(1.0) and inst[0].pe_direito == 0.0          # fundação → térreo
    assert inst[1].altura == pytest.approx(3.0) and inst[1].pe_direito == pytest.approx(1.0)
    assert inst[-2].altura == pytest.approx(2.88)                                         # último tipo → cobertura
    with pytest.raises(AttributeError, match="pe_direito"):
        e.pavimentos[0].altura                                                            # o campo antigo saiu


def test_fundacao_nova_tem_pe_direito_zero_e_o_terreo_fica_com_a_distancia():
    e = Edificio("E", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    fund = garantir_fundacao(e)
    assert (fund.cota, fund.pe_direito) == (-1.0, 0.0)
    assert e.pavimentos[1].pe_direito == 1.0                        # 0,00 − (−1,00)


def test_planta_vizinha():
    e = Edificio("E", pavimentos=[Pavimento("F", -1.0, 0.0, "Fundação", id="F"), Pavimento("T", 0.0, 1.0, id="T"),
                                  Pavimento("C", 3.0, 3.0, id="C")])
    assert el.planta_vizinha(e, "T", +1) == "C" and el.planta_vizinha(e, "T", -1) == "F"
    assert el.planta_vizinha(e, "C", +1) == "" and el.planta_vizinha(e, "F", -1) == ""
