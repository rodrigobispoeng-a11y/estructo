"""Revisão de 26/12/2026: a faixa «atende» da ligação metálica não fica quando as medidas novas não formam ligação; o caso novo tem nome só dele."""
from __future__ import annotations

import pytest

from estructo.aco import ligacao_tipos as lt
from estructo_ui.janelas import calculadora_ligacao_metalica as cj


@pytest.fixture
def janela(qtbot):
    j = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    return j


def test_medida_que_nao_forma_ligacao_tira_a_faixa_do_calculo_anterior(janela):
    janela.tipo.setCurrentIndex(janela.tipo.findData(lt.CHAPA_SIMPLES))
    janela.apoio.setCurrentIndex(next(i for i in range(janela.apoio.count()) if "outra viga" in janela.apoio.itemText(i)))
    janela.calcular()
    assert janela.estado.estado == "atualizado" and janela.resultado is not None
    janela.desnivel.setValue(-300)                      # a viga de apoio fica baixa demais
    assert janela.resultado is None and "baixa demais" in janela.erro.text()
    assert janela.estado.estado == "desatualizado"
    assert not janela.barra_resultados.isVisibleTo(janela)


def test_caso_acrescentado_depois_de_tirar_um_do_meio_nao_repete_o_nome(janela):
    janela.acrescentar_caso()
    janela.acrescentar_caso()                           # ELU 1, 2 e 3
    janela.casos.setCurrentCell(1, 0)
    janela.tirar_caso()
    janela.acrescentar_caso()
    assert list(janela._casos()) == ["ELU 1", "ELU 3", "ELU 4"]
