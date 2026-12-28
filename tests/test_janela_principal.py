"""B.2: shell do Conceito A na janela principal (ribbon por etapa desde a D.2B, ADR-0003)."""
import pytest

from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ABAS, GRANDE

ABAS_DO_MODELO = ["Modelo", "Pilares", "Vigas", "Lajes", "Fundações", "Instalações", "Desenho", "Ver"]  # Desenho: J.3g  # ACESSO-FERRAMENTAS 3.4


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
    """Cada comando numa aba só, menos Mover, Copiar e Espelhar, que o Eng. Rodrigo pediu em todas as abas de elemento
    (07/12/2026): esses aparecem na aba Modelo e nas de elemento, uma vez por aba."""
    from estructo_ui.ribbon import COMANDOS_EM_VARIAS_ABAS
    ids = [item.id for aba in ABAS for grupo in aba.grupos for item in grupo.itens
           if item.id not in COMANDOS_EM_VARIAS_ABAS and item.id not in aba.copias]     # copias: IU.RM1
    assert len(ids) == len(set(ids))
    for aba in ABAS:
        repetidos = [i.id for g in aba.grupos for i in g.itens if i.id in COMANDOS_EM_VARIAS_ABAS]
        assert len(repetidos) == len(set(repetidos)), aba.nome


def test_mover_copiar_espelhar_em_todas_as_abas_de_elemento():
    """Pedido de 07/12/2026 14h01 Cuiabá: as abas de elemento (Pilares, Vigas, Lajes com escadas, Fundações,
    Contenções com muros, Piscinas, Volumetria e Sondagens) têm Mover, Copiar e Espelhar."""
    from estructo_ui.ribbon import COMANDOS_EM_VARIAS_ABAS
    for nome in ("Modelo", "Pilares", "Vigas", "Lajes", "Fundações", "Contenções", "Piscinas", "Volumetria",
                 "Sondagens"):
        aba = next(a for a in ABAS if a.nome == nome)
        ids = {i.id for g in aba.grupos for i in g.itens}
        assert set(COMANDOS_EM_VARIAS_ABAS) <= ids, nome


def test_toda_aba_tem_comando_grande():
    for aba in ABAS:
        assert any(i.tamanho == GRANDE for g in aba.grupos for i in g.itens), aba.nome


def test_ambiente_acompanha_etapa_e_aba(janela):
    assert janela.barra_topo.ambiente.text() == "Modelo"
    janela.ribbon.setCurrentIndex(3)
    assert janela.barra_topo.ambiente.text() == "Modelo › Lajes"
    janela.trocar_etapa(4)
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
    assert nomes[:3] == ["Edifícios", "Critérios", "Materiais"]   # ADR-0003 rev. 1
    assert "Pranchas" in nomes


def test_vista_principal_unica_identificada_em_construcao(janela):
    from PySide6.QtWidgets import QFrame
    assert janela.centralWidget() is janela.abas_centrais      # sem a divisão Planta/3D
    assert janela.abas_centrais.count() == 1 and janela.abas_centrais.widget(0) is janela.inicio
    # sem projeto, o Início mostra os edifícios recentes (07/11/2026); com projeto, a vista principal
    assert janela.inicio.currentWidget() is janela.pagina_recentes
    janela.definir_projeto(__import__("estructo.modelo", fromlist=["Projeto"]).Projeto())
    assert janela.inicio.currentWidget() is janela.vista_principal
    aviso = janela.findChild(QFrame, "avisoConstrucao_3d")
    assert aviso is not None and aviso.isVisible()
    assert janela.findChild(QFrame, "avisoConstrucao_planta") is None


def test_comando_ainda_nao_implementado_avisa(janela, qtbot):
    # P.10 (13/11/2026): o botão em construção fica bloqueado; o registro (atalho, linha de comando) ainda avisa
    # Sondagem ganhou ação na P.17f (22/11/2026); o Memorial da contenção continua em construção
    assert not janela.ribbon.botoes["geotecnia.memorial"].isEnabled()
    janela.registro.executar("geotecnia.memorial")
    assert janela.lista_comandos.item(0).text() == "Memorial da contenção: comando em construção"
    assert "em construção" in janela.statusBar().currentMessage()


def test_barra_de_estado(janela):
    assert janela.unidades.text().startswith("Unidades: tf")
    # J.19: os modos do AutoCAD, mais No eixo e Ortogonal; os mais usados com botão na barra
    assert tuple(janela.capturas) == ("Extremidade", "Ponto médio", "Centro", "Centro geométrico", "Nó", "Quadrante",
                                      "Interseção", "Extensão", "Inserção", "Perpendicular", "Tangente",
                                      "Mais próximo", "Interseção aparente", "Paralelo", "No eixo", "Ortogonal")
    assert set(janela.botoes_captura) == {"Extremidade", "Ponto médio", "Interseção", "Perpendicular", "Mais próximo",
                                          "No eixo", "Ortogonal"}
    # Início: barra de navegação; linha de comando, XYZ e capturas só no editor (estudo de 07/11/2026)
    janela.statusBar().clearMessage()          # P.15a: a mensagem temporária esconde a navegação (não sobrepõe)
    assert not janela.linha_comando.isVisible() and janela.estado_navegacao.isVisible()
    janela.statusBar().showMessage("aviso")
    assert not janela.estado_navegacao.isVisible() and not janela.estado_modelo.isVisible()
    janela.statusBar().clearMessage()
    assert janela.estado_navegacao.isVisible() and janela.estado_modelo.isVisible()
    from estructo_ui.navegador import Alvo
    janela.definir_projeto(__import__("estructo.modelo", fromlist=["Projeto"]).Projeto())
    janela.abrir_editor(Alvo("Planta de formas", "Torre › Tipo", "Modelador estrutural", 2, "formas"))
    assert janela.linha_comando.isVisible() and janela.coordenadas.isVisible()
    assert all(c.isVisible() for c in janela.botoes_captura.values())
    assert not janela.estado_navegacao.isVisible()
    assert not janela.estado_modelo.isVisible()          # 21/11/2026: no editor, só o ⚠ da direita
