"""ES.6 (28/11/2026, varredura automática de comandos da otimização geral): «Fundações › Resultados» sem
processamento guardado pede o Dimensionar; se o global foi cancelado (ou não deixou resultado), o Dimensionar chamava o
Resultados de novo, que pedia o Dimensionar outra vez, um global atrás do outro até a pilha estourar e o programa
fechar. Oráculo: um pedido de Resultados roda o global no máximo uma vez e volta."""
from types import SimpleNamespace

import pytest

from estructo import execucao_global as eg
from estructo_ui.janela_principal import JanelaPrincipal


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    return j


@pytest.mark.parametrize("cancelado", [True, False])
def test_resultados_das_fundacoes_sem_resultado_nao_entra_em_laco(janela, monkeypatch, cancelado):
    e = SimpleNamespace(id="E1", nome="Edifício", pavimentos=[SimpleNamespace(sapatas=[object()], blocos=[])])
    monkeypatch.setattr(janela, "_edificio_de_trabalho", lambda: e)
    chamadas = []

    def global_vazio(grupos, titulo="", edificio=None, detalhar=False):
        chamadas.append(titulo)
        assert len(chamadas) < 5, "o Resultados e o Dimensionar entraram em laço"
        return eg.ResultadoGlobal((), cancelado=cancelado)
    monkeypatch.setattr(janela, "processar_global", global_vazio)
    janela.processamentos_sapatas.pop("E1", None)
    janela.processamentos_blocos.pop("E1", None)
    janela.mostrar_resultados_fundacoes()
    assert chamadas == ["Dimensionar fundações"]
