"""B.2: shell do Conceito A na janela principal (ribbon por etapa desde a D.2B, ADR-0003)."""
import pytest

from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ABAS, GRANDE

ABAS_DO_MODELO = ["Estrutura", "Referências", "Editar", "Instalações", "Ver"]  # ACESSO-FERRAMENTAS 3.4


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_abre_na_etapa_modelo_como_no_conceito_a(janela):
    assert janela.etapa_atual == 2
    assert janela.ribbon.nomes_das_abas() == ABAS_DO_MODELO


def test_ids_de_comando_unicos():
    ids = [item.id for aba in ABAS for grupo in aba.grupos for item in grupo.itens]
    assert len(ids) == len(set(ids))


def test_toda_aba_tem_comando_grande():
    for aba in ABAS:
        assert any(i.tamanho == GRANDE for g in aba.grupos for i in g.itens), aba.nome


def test_ambiente_acompanha_etapa_e_aba(janela):
    assert janela.barra_topo.ambiente.text() == "Modelo › Estrutura"
    janela.ribbon.setCurrentIndex(2)
    assert janela.barra_topo.ambiente.text() == "Modelo › Editar"
    janela.trocar_etapa(4)
    assert janela.barra_topo.ambiente.text() == "Análise › Modelos"


def test_paineis_nas_areas_do_conceito_a(janela):
    from PySide6.QtCore import Qt
    area = janela.dockWidgetArea
    assert area(janela.painel_projeto) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert area(janela.painel_propriedades) == Qt.DockWidgetArea.RightDockWidgetArea
    for dock in (janela.painel_ocorrencias, janela.painel_processamento, janela.painel_comandos):
        assert area(dock) == Qt.DockWidgetArea.BottomDockWidgetArea


def test_arvore_tem_os_nos_do_projeto(janela):
    raiz = janela.modelo_arvore.item(0)
    nomes = [raiz.child(i).text() for i in range(raiz.rowCount())]
    assert nomes[:3] == ["Edifícios", "Critérios", "Materiais"]   # ADR-0003 rev. 1
    assert "Pranchas" in nomes


def test_vista_principal_unica_identificada_em_construcao(janela):
    from PySide6.QtWidgets import QFrame
    assert janela.centralWidget() is janela.vista_principal     # sem a divisão Planta/3D
    aviso = janela.findChild(QFrame, "avisoConstrucao_3d")
    assert aviso is not None and aviso.isVisible()
    assert janela.findChild(QFrame, "avisoConstrucao_planta") is None


def test_comando_ainda_nao_implementado_avisa(janela, qtbot):
    janela.ribbon.botoes["modelagem.eixos"].click()
    assert janela.lista_comandos.item(0).text() == "Eixos: comando em construção"
    assert "em construção" in janela.statusBar().currentMessage()


def test_barra_de_estado(janela):
    assert janela.unidades.text().startswith("Unidades: tf")
    assert set(janela.capturas) == {"Ponto", "Extrem.", "Interseção", "Perpend.", "Ortog."}
    assert janela.linha_comando.isVisible()
