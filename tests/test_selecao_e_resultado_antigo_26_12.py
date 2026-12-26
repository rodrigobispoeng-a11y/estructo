"""Revisão da janela principal linha a linha (26/12/2026): a tela e os comandos falam do mesmo elemento, e o resultado guardado de
antes da última mudança do modelo aparece com aviso.

Oráculo: o elemento criado pelo comando, e a marca do modelo antes e depois de um comando."""
from __future__ import annotations

import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el


@pytest.fixture
def cena(qtbot):
    from tests.test_cortes_edicao import _janela
    return _janela(qtbot)


def test_delete_depois_da_ia_apaga_o_que_a_tela_realca(cena):
    janela, planta, ed, tipo = cena
    antiga = tipo.vigas[0].id
    janela._selecionar_do_3d(frozenset({antiga}))
    nova = el.Viga("V99", pontos=[(1.0, 2.0), (3.0, 2.0)], b=0.15, h=0.5)
    assert janela._executar_dominio(cm.criar(ed, nova, tipo.id))
    janela._selecionar_do_3d(frozenset({antiga}))
    janela.realcar_ia([nova.id])
    assert planta.selecao == frozenset({nova.id}) == janela._selecao_3d
    assert janela.apagar_selecao()
    ids = {v.id for v in tipo.vigas}
    assert antiga in ids and nova.id not in ids


def test_resultado_de_antes_da_mudanca_avisa(cena):
    janela, _planta, ed, tipo = cena
    janela._marcas_processamentos = {("processamentos_vigas", tipo.id): janela._marca_do_calculo()}
    assert not janela._avisar_processamento_antigo("processamentos_vigas", tipo.id, "das vigas")
    viga = tipo.vigas[0]
    assert janela._executar_dominio(cm.alterar(ed, viga.id, h=viga.h + 0.1))
    assert janela._avisar_processamento_antigo("processamentos_vigas", tipo.id, "das vigas")
    assert "processamento das vigas" in janela.statusBar().currentMessage()


def test_resultados_das_vigas_abrem_com_o_aviso(cena, monkeypatch):
    from estructo_ui.janelas import resultados_vigas as rv
    janela, _planta, ed, tipo = cena

    class Falsa:
        def __init__(self, *_a):
            pass

        def show(self):
            pass
    monkeypatch.setattr(rv, "JanelaResultadosVigas", Falsa)
    proc = type("Proc", (), {"pavimento_id": tipo.id})()
    janela.pavimento_atual = tipo.id
    janela.processamentos_vigas = {tipo.id: proc}
    janela._marcas_processamentos = {("processamentos_vigas", tipo.id): janela._marca_do_calculo()}
    n = janela.lista_processamento.count()
    janela.mostrar_resultados_vigas()
    assert janela.lista_processamento.count() == n
    viga = tipo.vigas[0]
    assert janela._executar_dominio(cm.alterar(ed, viga.id, h=viga.h + 0.1))
    janela.mostrar_resultados_vigas()
    assert "O modelo mudou" in janela.lista_processamento.item(janela.lista_processamento.count() - 1).text()
