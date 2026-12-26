"""B.3: painéis acopláveis, layout salvo por usuário, restaurar padrão, troca de aba preserva contexto."""
import pytest
from PySide6.QtCore import QSettings, Qt

from estructo_ui.janela_principal import VERSAO_LAYOUT, JanelaPrincipal


@pytest.fixture
def configuracoes(tmp_path):
    return QSettings(str(tmp_path / "estructo.ini"), QSettings.Format.IniFormat)


def _janela(qtbot, configuracoes):
    j = JanelaPrincipal(configuracoes)
    qtbot.addWidget(j)
    j.show()
    return j


def test_paineis_sao_moveis_e_flutuantes(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    for dock in j.paineis():
        recursos = dock.features()
        assert recursos & dock.DockWidgetFeature.DockWidgetMovable
        assert recursos & dock.DockWidgetFeature.DockWidgetFloatable
        assert recursos & dock.DockWidgetFeature.DockWidgetClosable


def test_layout_do_usuario_volta_ao_reabrir(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    j.painel_propriedades.hide()
    j.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, j.painel_projeto)
    j.close()
    assert configuracoes.value("janela/versao_layout", type=int) == VERSAO_LAYOUT

    j2 = _janela(qtbot, configuracoes)
    assert not j2.painel_propriedades.isVisible()
    assert j2.dockWidgetArea(j2.painel_projeto) == Qt.DockWidgetArea.RightDockWidgetArea


def test_layout_de_outra_versao_e_ignorado(qtbot, configuracoes):
    configuracoes.setValue("janela/versao_layout", VERSAO_LAYOUT + 99)
    configuracoes.setValue("janela/estado", b"lixo")
    j = _janela(qtbot, configuracoes)
    assert j.dockWidgetArea(j.painel_projeto) == Qt.DockWidgetArea.LeftDockWidgetArea


def test_restaurar_layout_padrao(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    j.painel_itens.hide()
    j.painel_projeto.setFloating(True)
    j.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, j.painel_projeto)
    j.ribbon.botoes["janela.restaurar_layout"].click()
    assert j.painel_itens.isVisible()              # Início: Itens da pasta à mostra (perfil de área)
    assert not j.painel_propriedades.isVisible()   # Propriedades só no editor (estudo de 07/11/2026)
    assert not j.painel_projeto.isFloating()
    assert j.dockWidgetArea(j.painel_projeto) == Qt.DockWidgetArea.LeftDockWidgetArea
    assert j.dockWidgetArea(j.painel_propriedades) == Qt.DockWidgetArea.RightDockWidgetArea


def test_menu_de_paineis_lista_todos(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    textos = [a.text() for a in j.menu_paineis.actions()]
    assert textos == ["Edifícios", "Itens da pasta", "Propriedades", "Ocorrências", "Processamento", "Comandos",
                      "Tabelas", "Central de avisos"]                  # P.13b: o painel da Central


def test_troca_de_aba_preserva_selecao(qtbot, configuracoes):
    j = _janela(qtbot, configuracoes)
    raiz = j.modelo_arvore.item(0)
    indice = raiz.child(2).index()  # Pavimentos
    j.arvore.setCurrentIndex(indice)
    for etapa in range(1, 11):
        j.trocar_etapa(etapa)
        for i in range(j.ribbon.count()):
            j.ribbon.setCurrentIndex(i)
    assert j.arvore.currentIndex() == indice
    assert j.arvore.selectionModel().isSelected(indice)
