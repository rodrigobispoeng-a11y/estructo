"""ADR-0003 rev. 1 (07/11/2026): árvore de edifícios com miniaturas e vista principal única.

Teste de tela, sem cálculo: a vista mostra o item escolhido e o clique abre o modelador ou o
editor gráfico (ainda "em construção")."""
import pytest
from PySide6.QtCore import QItemSelectionModel, QPoint, Qt

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.navegador import alvo_do_item

SEL = QItemSelectionModel.SelectionFlag


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(Projeto(obra=Obra("Obra A"), edificios=[
        Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                      Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8)]),
        Edificio("Garagem", pavimentos=[Pavimento("Subsolo", -3.0, 3.0, "Térreo")])]))
    return j


def _selecionar(janela, item):
    janela.arvore.selectionModel().select(item.index(), SEL.ClearAndSelect)


def _tipo(janela):
    return janela.nos["Edifícios"].child(0).child(0)   # Torre › Tipo (de cima para baixo)


def test_sem_projeto_vista_orienta_e_clique_nao_abre_nada(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    assert j.vista_principal.alvo is None
    assert "Abra um projeto" in j.vista_principal.dica.text()
    assert j.miniaturas.count() == 0
    qtbot.mouseClick(j.vista_principal.corpo, Qt.MouseButton.LeftButton)
    assert j.lista_comandos.count() == 0


def test_arvore_de_edificios_tem_grupos_por_pavimento(janela):
    torre = janela.nos["Edifícios"].child(0)
    assert [torre.child(i).text() for i in range(torre.rowCount())] == ["Tipo (×8)", "Térreo"]
    tipo = _tipo(janela)
    assert [tipo.child(i).text() for i in range(tipo.rowCount())] == ["Formas", "Pilares", "Vigas", "Lajes"]
    assert tipo.child(2).data() == ("grupo", janela.projeto.edificios[0].id, janela.projeto.edificios[0].pavimentos[1].id, "vigas")


def test_abre_no_3d_da_estrutura_com_miniaturas_dos_edificios(janela):
    assert janela.vista_principal.alvo.titulo == "Estrutura 3D"
    assert janela.vista_principal.titulo.text().strip() == "Estrutura 3D • Obra A"
    assert janela.miniaturas.rotulos() == ["Torre", "Garagem"]


def test_selecionar_edificio_mostra_o_3d_dele_e_os_pavimentos(janela):
    _selecionar(janela, janela.nos["Edifícios"].child(0))
    assert janela.vista_principal.titulo.text().strip() == "Estrutura 3D • Torre"
    assert janela.miniaturas.rotulos() == ["Tipo (×8)", "Térreo"]


def test_selecionar_elemento_mostra_na_vista_e_miniaturas_da_subpasta(janela):
    _selecionar(janela, _tipo(janela).child(2))   # Vigas
    assert janela.vista_principal.titulo.text().strip() == "Vigas • Torre › Tipo (×8)"
    # grupo ainda sem elementos: as miniaturas são as da pasta do pavimento, com Vigas marcada
    assert janela.miniaturas.rotulos() == ["Formas", "Pilares", "Vigas", "Lajes"]
    assert janela.miniaturas.currentItem().text() == "Vigas"


def test_selecionar_criterios_nao_troca_a_vista(janela):
    _selecionar(janela, janela.nos["Edifícios"].child(1))
    _selecionar(janela, janela.nos["Critérios"])
    assert janela.vista_principal.titulo.text().strip() == "Estrutura 3D • Garagem"


def test_clicar_miniatura_seleciona_na_arvore(janela, qtbot):
    _selecionar(janela, _tipo(janela))
    item = janela.miniaturas.item(0)                       # Formas
    janela.miniaturas.itemClicked.emit(item)
    assert janela.vista_principal.titulo.text().strip() == "Planta de formas • Torre › Tipo (×8)"
    atual = janela.modelo_arvore.itemFromIndex(janela.arvore.currentIndex())
    assert atual.text() == "Formas"


def test_clique_na_planta_de_formas_abre_o_modelador(janela, qtbot):
    janela.trocar_etapa(5)
    _selecionar(janela, _tipo(janela).child(0))
    qtbot.mouseClick(janela.vista_principal.corpo, Qt.MouseButton.LeftButton, pos=QPoint(40, 40))
    assert janela.etapa_atual == 2
    assert janela.lista_comandos.item(0).text() == "Modelador estrutural (Torre › Tipo (×8)): em construção"


def test_clique_num_elemento_abre_o_editor_grafico(janela, qtbot):
    _selecionar(janela, _tipo(janela).child(1))   # Pilares
    qtbot.mouseClick(janela.vista_principal.corpo, Qt.MouseButton.LeftButton)
    assert janela.etapa_atual == 6
    assert janela.lista_comandos.item(0).text().startswith("Editor gráfico de pilares (Torre › Tipo (×8))")


def test_duplo_clique_na_miniatura_abre_o_editor(janela):
    _selecionar(janela, _tipo(janela))
    janela.miniaturas.itemDoubleClicked.emit(janela.miniaturas.item(3))   # Lajes
    assert "Editor gráfico de lajes" in janela.lista_comandos.item(0).text()


def test_alvo_ignora_nos_que_nao_sao_estrutura():
    assert alvo_do_item(("material", "x"), {}) is None
    assert alvo_do_item(None, {}) is None
    assert alvo_do_item(("grupo", "e", "p", "formas"), {"e": "Torre", "p": "Tipo"}).editor == "modelador"


def test_itens_da_pasta_em_coluna_ao_lado_da_arvore_como_no_tqs(janela):
    from PySide6.QtWidgets import QListView
    assert janela.dockWidgetArea(janela.painel_itens) == Qt.DockWidgetArea.LeftDockWidgetArea
    arvore = janela.painel_projeto.geometry()
    itens = janela.painel_itens.geometry()
    assert itens.left() >= arvore.right()                       # ao lado, não embaixo
    assert janela.miniaturas.viewMode() == QListView.ViewMode.ListMode
    assert janela.miniaturas.flow() == QListView.Flow.TopToBottom   # uma linha por item
    _selecionar(janela, _tipo(janela).child(2))
    assert janela.rotulo_pasta.text() == "Tipo (×8)"           # a pasta cujos itens aparecem
    _selecionar(janela, janela.nos["Edifícios"].child(0))
    assert janela.rotulo_pasta.text() == "Torre"
