"""Tela inicial no modelo do Gerenciador do TQS (ADR-0003 rev. 2, estudo de 07/11/2026).

Teste de tela, sem cálculo: árvore com as pastas do TQS, coluna com os produtos da pasta,
vista só para ver, editor numa aba, perfil de área e etapa trazida pela pasta."""
import pytest
from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtWidgets import QTreeWidgetItem

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.navegador import Alvo, EditorEmConstrucao, alvo_do_item, etapa_da_pasta, produtos_da_pasta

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


def _clicar(janela, item):
    """Clique do usuário: seleciona e emite o clicked da árvore (que traz a etapa)."""
    _selecionar(janela, item)
    janela.arvore.clicked.emit(item.index())


def _torre(janela):
    return janela.nos["Edifícios"].child(0)


def _tipo(janela):
    return janela.pavimentos_do_edificio(_torre(janela))[0]   # Tipo (×8), de cima para baixo


def _filhos(item):
    return [item.child(i).text() for i in range(item.rowCount())]


# --- árvore -------------------------------------------------------------------------------
def test_arvore_no_modelo_do_tqs(janela):
    torre = _torre(janela)
    assert _filhos(torre) == ["Espacial", "Pilares", "Fundações", "Contenções", "Piscinas e reservatórios",
                              "Pavimentos", "Anotações", "Compatibilização", "Memorial",
                              "Lista de emissão"]
    # decisão 4a; Contenções e Piscinas pedidas em 07/11/2026; Anotações e Compatibilização no D.2O.1
    assert [p.text() for p in janela.pavimentos_do_edificio(torre)] == ["Tipo (×8)", "Térreo"]
    # a planta de formas é o próprio pavimento; demais pastas pedidas em 07/11/2026, como no TQS
    # PV.1 (15/12/2026): a pasta Grelha do pavimento (grelha ELU e ELS); PL.1: Pilares (relatórios como o TQS)
    assert _filhos(_tipo(janela)) == ["Vigas", "Lajes", "Pilares", "Grelha", "Escadas", "Elementos especiais", "Reservatórios", "Volumetria",
                                      "Plantas", "Referências externas", "Listagens", "Desenhos", "Dados",
                                      "Critérios"]


def test_pastas_novas_do_pavimento_trocam_etapa_e_abrem_janelas(janela, monkeypatch):
    tipo = _tipo(janela)
    por_nome = {tipo.child(i).text(): tipo.child(i) for i in range(tipo.rowCount())}
    for nome, etapa in (("Reservatórios", 5), ("Desenhos", 7), ("Listagens", 7), ("Dados", 1), ("Plantas", 7)):
        _clicar(janela, por_nome[nome])
        assert janela.etapa_atual == etapa, nome
    _selecionar(janela, por_nome["Plantas"])
    assert janela.itens.titulos_das_secoes()[0].startswith("Plantas de formas")
    abertos = []
    monkeypatch.setattr(janela, "editar_edificio", lambda eid=None: abertos.append(("edificio", eid)))
    monkeypatch.setattr(janela, "editar_criterios", lambda *a, **k: abertos.append(("criterios",)))
    for nome in ("Dados", "Critérios"):
        _selecionar(janela, por_nome[nome])
        janela.abrir_editor(janela.vista_principal.alvo)
    assert abertos == [("edificio", por_nome["Dados"].data()[1]), ("criterios",)]
    assert janela.abas_centrais.count() == 1      # nenhuma aba de editor para Dados e Critérios


# --- coluna de itens -------------------------------------------------------------------------
def test_sem_projeto_vista_orienta_e_coluna_vazia(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    assert j.vista_principal.alvo is None
    assert "Abra um projeto" in j.vista_principal.dica.text()
    assert j.itens.rotulos() == [] and not j.vista_principal.botao_abrir.isEnabled()


def test_abre_no_3d_da_estrutura_com_os_edificios_na_coluna(janela):
    assert janela.vista_principal.titulo.text().strip() == "Estrutura 3D • Obra A"
    assert janela.itens.titulos_das_secoes() == ["Edifícios"]
    assert janela.itens.rotulos() == ["Torre", "Garagem"]


def test_coluna_mostra_produtos_da_pasta_e_nao_repete_a_arvore(janela):
    _selecionar(janela, _tipo(janela).child(0))   # Vigas
    assert janela.itens.titulos_das_secoes() == ["Armação de vigas", "Pranchas", "Relatórios", "Listagens"]
    # sem cálculo, nenhuma viga detalhada ainda; a pasta traz o relatório do grupo (R.1, pedido do Eng. Rodrigo de
    # 28/11/2026: «dentro de cada pasta de grupo de elementos, mantenha os relatórios daquele grupo»)
    # R.8 (22/12/2026): na pasta do pavimento entra também o relatório geral de vigas dele
    assert janela.itens.rotulos() == ["Relatório geral de vigas", "Relatório de vigas"]
    assert "Lajes" not in janela.itens.rotulos()
    assert janela.itens.caminho_texto() == "Edifícios › Torre › Tipo (×8) › Vigas"
    _selecionar(janela, _tipo(janela))
    # PV.1 (15/12/2026): os produtos do pavimento ficam nas subpastas dele (Vigas, Lajes, Grelha, Plantas, Listagens)
    assert janela.itens.titulos_das_secoes() == ["Modelo estrutural"]
    assert janela.itens.rotulos() == ["Planta de formas"]


def test_produto_tem_estado_e_miniatura(janela):
    _selecionar(janela, _tipo(janela))
    item = janela.itens.produtos_visiveis()[0]
    assert item.text(1) == "○" and "Sem processamento" in item.toolTip(1)
    assert not item.icon(0).isNull()


def test_busca_filtra_os_produtos(janela):
    janela.itens.busca.setText("garag")
    assert janela.itens.rotulos() == ["Garagem"]
    janela.itens.busca.clear()
    assert janela.itens.rotulos() == ["Torre", "Garagem"]


def test_caminho_clicavel_volta_para_a_pasta(janela):
    _selecionar(janela, _tipo(janela).child(1))   # Lajes
    janela.itens.botoes_caminho[1].click()        # Torre
    atual = janela.modelo_arvore.itemFromIndex(janela.arvore.currentIndex())
    assert atual.text() == "Torre"
    assert janela.vista_principal.titulo.text().strip() == "Estrutura 3D • Torre"


def test_escolher_produto_mostra_na_vista(janela):
    _selecionar(janela, janela.nos["Edifícios"].child(0).child(5))   # Pavimentos
    assert janela.itens.rotulos() == ["Tipo (×8)", "Térreo"]
    item = janela.itens.produtos_visiveis()[1]
    janela.itens.lista.itemClicked.emit(item, 0)
    assert janela.vista_principal.titulo.text().strip() == "Planta de formas • Torre › Térreo"


# --- vista e editor ----------------------------------------------------------------------
def test_clique_simples_na_vista_nao_abre_editor(janela, qtbot):
    qtbot.mouseClick(janela.vista_principal.corpo, Qt.MouseButton.LeftButton)
    assert janela.abas_centrais.count() == 1 and janela.lista_comandos.count() == 0


def test_duplo_clique_abre_o_modelador_numa_aba(janela, qtbot):
    janela.trocar_etapa(5)
    _selecionar(janela, _tipo(janela))
    qtbot.mouseDClick(janela.vista_principal.corpo, Qt.MouseButton.LeftButton)
    assert janela.abas_centrais.count() == 2 and janela.no_editor()
    editor = janela.abas_centrais.currentWidget()
    assert isinstance(editor, EditorEmConstrucao) and editor.alvo.modelador
    assert janela.etapa_atual == 2
    assert janela.lista_comandos.item(0).text() == "Modelador estrutural (Torre › Tipo (×8)): em construção"


def test_botao_abre_editor_grafico_e_reusa_a_aba(janela):
    """Pedido de 23/11/2026: a pasta Vigas abre o editor de armaduras no detalhe dela; sem detalhe, não abre a aba
    «em construção» (antes abria) e a barra diz como gerar (ver test_editor_pasta_23_11)."""
    _selecionar(janela, _tipo(janela).child(0))   # Vigas
    assert janela.vista_principal.botao_abrir.text() == "Abrir no editor"
    janela.vista_principal.botao_abrir.click()
    janela.abas_centrais.setCurrentIndex(0)
    janela.vista_principal.botao_abrir.click()
    assert janela.abas_centrais.count() == 1
    assert "Detalhar elementos" in janela.statusBar().currentMessage()


def test_fechar_editor_volta_ao_inicio_e_inicio_nao_fecha(janela):
    _selecionar(janela, _tipo(janela))
    janela.vista_principal.botao_abrir.click()
    janela.fechar_editor(1)
    janela.fechar_editor(0)
    assert janela.abas_centrais.count() == 1 and not janela.no_editor()


def test_perfil_de_area_inicio_e_editor(janela):
    assert janela.painel_itens.isVisible() and not janela.painel_propriedades.isVisible()
    assert janela.estado_navegacao.text() == "Obra: Obra A   Item: Estrutura 3D"
    _selecionar(janela, _tipo(janela).child(1))
    assert janela.estado_navegacao.text() == "Edifício: Torre   Pavimento: Tipo (×8)   Item: Lajes"
    _selecionar(janela, _tipo(janela))            # 23/11/2026: a pasta Lajes sem detalhe não abre aba; o modelador
    janela.vista_principal.botao_abrir.click()
    assert janela.painel_propriedades.isVisible() and not janela.painel_itens.isVisible()
    janela.abas_centrais.setCurrentIndex(0)
    assert janela.painel_itens.isVisible() and not janela.painel_propriedades.isVisible()


def test_duplo_clique_no_produto_abre_editor(janela):
    _selecionar(janela, _tipo(janela))
    janela.itens.lista.itemDoubleClicked.emit(janela.itens.produtos_visiveis()[0], 0)
    assert janela.abas_centrais.count() == 2


# --- etapa trazida pela pasta (decisão 2a) ---------------------------------------------------
def test_clicar_na_pasta_traz_a_etapa_e_a_aba(janela):
    _clicar(janela, _tipo(janela).child(0))                  # Vigas
    assert janela.etapa_atual == 5 and janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Vigas"
    _clicar(janela, _torre(janela).child(1))                  # Pilares
    assert janela.ribbon.tabText(janela.ribbon.currentIndex()) == "Pilares"
    _clicar(janela, _torre(janela).child(0))                  # Espacial
    assert janela.etapa_atual == 4
    _clicar(janela, _tipo(janela))                            # pavimento: modelo
    assert janela.etapa_atual == 2


def test_selecao_por_codigo_nao_troca_etapa(janela):
    janela.trocar_etapa(7)
    _selecionar(janela, _tipo(janela).child(0))
    assert janela.etapa_atual == 7


# --- fundo escuro (decisão 5a) ---------------------------------------------------------------
def test_fundo_escuro_opcional(janela):
    from estructo_ui.tema import CORES
    assert not janela.vista_principal.fundo_escuro
    janela.vista_principal.definir_fundo_escuro(True)
    assert CORES.fundo_vista_escuro in janela.vista_principal.corpo.styleSheet()


# --- funções puras ---------------------------------------------------------------------------
def test_alvos_e_etapas_das_pastas():
    r = {"e": "Torre", "p": "Tipo"}
    assert alvo_do_item(("material", "x"), r) is None and alvo_do_item(None, r) is None
    assert alvo_do_item(("pavimento", "e", "p"), r) == Alvo("Planta de formas", "Torre › Tipo", "Modelador estrutural", 2, "formas")
    assert alvo_do_item(("pasta_edificio", "e", "espacial"), r).editor == "Visualizador de pórtico"
    assert alvo_do_item(("grupo", "e", "p", "lajes"), r).editor == "Editor gráfico de lajes"
    assert etapa_da_pasta(("grupo", "e", "p", "escadas")) == (5, "Outros")
    assert etapa_da_pasta(("edificios",)) is None
    secoes = produtos_da_pasta(("pasta_edificio", "e", "espacial"), r)
    assert [s.titulo for s in secoes] == ["Pórtico espacial", "Estabilidade global", "Edifício 3D"]
    assert secoes[2].produtos[0].alvo.miniatura == "edificio"
