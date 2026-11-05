"""B.2: shell do Conceito A na janela principal."""
import pytest

from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ABAS, GRANDE

# PLANEJAMENTO 3 (Critérios depois de Projeto, C.10.2; Reservatórios e Muros de arrimo depois de Fundações, C.11)
ORDEM_PLANEJAMENTO = ["Projeto", "Critérios", "Modelagem", "Vigas", "Pilares", "Lajes", "Fundações", "Reservatórios",
                      "Muros de arrimo", "Protensão", "Análise", "Detalhamento", "BIM"]


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_abas_do_ribbon_na_ordem_do_planejamento(janela):
    assert janela.ribbon.nomes_das_abas() == ORDEM_PLANEJAMENTO


def test_ids_de_comando_unicos():
    ids = [item.id for aba in ABAS for grupo in aba.grupos for item in grupo.itens]
    assert len(ids) == len(set(ids))


def test_toda_aba_tem_comando_grande():
    for aba in ABAS:
        assert any(i.tamanho == GRANDE for g in aba.grupos for i in g.itens), aba.nome


def test_ambiente_acompanha_aba(janela):
    assert janela.barra_topo.ambiente.text() == "Modelagem"
    janela.ribbon.setCurrentIndex(janela.ribbon.nomes_das_abas().index("Análise"))
    assert janela.barra_topo.ambiente.text() == "Análise"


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
    assert nomes[:3] == ["Critérios", "Materiais", "Pavimentos"]
    assert "Pranchas" in nomes


def test_vistas_identificadas_em_construcao(janela):
    from PySide6.QtWidgets import QFrame
    for tipo in ("planta", "3d"):
        aviso = janela.findChild(QFrame, f"avisoConstrucao_{tipo}")
        assert aviso is not None and aviso.isVisible()


def test_comando_ainda_nao_implementado_avisa(janela, qtbot):
    janela.ribbon.botoes["modelagem.viga"].click()
    assert janela.lista_comandos.item(0).text() == "Viga: comando em construção"
    assert "em construção" in janela.statusBar().currentMessage()


def test_barra_de_estado(janela):
    assert janela.unidades.text().startswith("Unidades: tf")
    assert set(janela.capturas) == {"Ponto", "Extrem.", "Interseção", "Perpend.", "Ortog."}
    assert janela.linha_comando.isVisible()
