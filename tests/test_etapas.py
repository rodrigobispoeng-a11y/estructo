"""D.2B.1 e D.2B.2: registro por etapa, limites de crescimento, barra de etapas e barra superior.

Oráculo: docs/interface/ACESSO-FERRAMENTAS.md (ADR-0003 aprovado), seções 3.2, 3.3, 3.4 e 5.
"""
import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence

from estructo.criterios import POR_CHAVE
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo_ui.comandos import APELIDOS, FORA_DAS_ETAPAS, RegistroComandos, normalizar
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ABA_VER, CONTEXTUAIS, ETAPAS, GRANDE, LIMITES
from estructo_ui.ribbon_aco import ARRANJO

# Tabela 3.3 e coluna "Abas (antes de Ver)" da tabela 3.4; R.13 (24/12/2026): as abas quase vazias foram reunidas
ABAS_POR_ETAPA = {
    "Projeto": ["Projeto"],
    # D.2L, J.3g; IU.RM1 (26/12/2026): as duas da estrutura metálica só aparecem no edifício metálico
    "Modelo": ["Modelo", "Estrutura metálica", "Ligações e fabricação", "Pilares", "Vigas", "Lajes", "Fundações", "Instalações",
               "Desenho"],
    "Cargas": ["Cargas"],
    "Análise": ["Análise"],
    "Dimensionamento": ["Vigas", "Pilares", "Lajes", "Fundações", "Outros", "Protensão"],
    "Armaduras": ["Armaduras"],
    "Documentação": ["Documentação"],
    "BIM": ["IFC e coordenação", "TQS", "Tekla", "Volumetria"],   # N.2 (12/11/2026)
    # ADR-0003 rev. 3: etapas 9 e 10 sempre visíveis (TIP-02, TIP-03; decisão do Eng. Rodrigo em 07/11/2026)
    "Geotecnia": ["Sondagens", "Contenções", "Piscinas"],   # PS.3b (pedido do Eng. Rodrigo, 28/11/2026)
    "Protensão": ["Vigas protendidas"],
    # FER-03 (pedido do Eng. Rodrigo em 09/11/2026): Ferramentas sai da barra superior e vira a etapa 11
    "Ferramentas": ["Ferramentas", "Calculadora"],   # P.12 (pedido de 13/11/2026)
}


@pytest.fixture
def registro(qapp, tmp_path):
    return RegistroComandos(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


# --- declaração -----------------------------------------------------------------------
def test_etapas_na_ordem_da_tabela():
    assert [(e.numero, e.nome) for e in ETAPAS] == list(enumerate(ABAS_POR_ETAPA, start=1))


def test_abas_de_cada_etapa():
    for e in ETAPAS:
        assert [a.nome for a in e.abas] == ABAS_POR_ETAPA[e.nome], e.nome


def test_limites_de_crescimento():
    assert len(ETAPAS) <= LIMITES["etapas"]
    for e in ETAPAS:
        do_aco = [a for a in e.abas if a.nome in ARRANJO]                 # IU.RM1: só no edifício metálico
        assert len(e.abas) - len(do_aco) + 1 <= LIMITES["abas_por_etapa"], e.nome   # +1: aba Ver
        assert len(e.abas) + 1 <= LIMITES["abas_por_etapa_no_aco"], e.nome
    for aba in [a for e in ETAPAS for a in e.abas] + [ABA_VER] + list(CONTEXTUAIS):
        assert 1 <= len(aba.grupos) <= LIMITES["grupos_por_aba"], aba.nome
        for g in aba.grupos:
            assert g.itens, f"{aba.nome}/{g.nome} vazio"
            assert sum(i.tamanho == GRANDE for i in g.itens) <= LIMITES["grandes_por_grupo"], g.nome


def test_dimensionamento_tem_os_mesmos_grupos_em_todo_tipo():
    dimensionamento = next(e for e in ETAPAS if e.nome == "Dimensionamento")
    comuns = ["Processar", "Resultados", "Relatório"]
    for aba in dimensionamento.abas:
        assert [g.nome for g in aba.grupos][-3:] == comuns, aba.nome


def test_criterios_dos_grupos_existem_no_catalogo():
    for aba in [a for e in ETAPAS for a in e.abas] + [ABA_VER]:
        for g in aba.grupos:
            for chave in g.criterios:
                assert chave in POR_CHAVE, f"{aba.nome}/{g.nome}: {chave}"


# --- registro -------------------------------------------------------------------------
def test_comando_sabe_etapa_e_caminho(registro):
    viga = registro.obter("modelagem.viga")
    assert (viga.etapa, viga.etapa_nome, viga.caminho) == (2, "Modelo", "Modelo › Vigas › Criar")
    # Decisão de 16/11/2026: o grupo Interface saiu da aba Ver e foi para Ferramentas.
    assert registro.obter("janela.paineis").caminho == "Ferramentas › Ferramentas › Interface"
    assert registro.obter("ver.lado_a_lado").etapa == FORA_DAS_ETAPAS
    editar = registro.obter("vigas.editar")
    assert editar.contexto == ("viga",) and editar.caminho == "Modificar | Viga › Tipo"
    assert registro.obter("projeto.criterios").criterios   # ⚙ da Central
    assert "gama_z_nos_fixos" in registro.obter("analise.estabilidade").criterios


def test_todo_comando_aparece_na_busca(registro):
    """Seção 5: pelo rótulo e por cada palavra-chave declarada."""
    for c in registro.todos():
        assert c in registro.pesquisar(c.rotulo), c.id
        for palavra in c.palavras:
            assert c in registro.pesquisar(palavra), (c.id, palavra)


def test_busca_por_palavra_chave_e_caminho(registro):
    assert "programa.camadas" in [c.id for c in registro.pesquisar("layerst")]
    assert "programa.configuracoes" in [c.id for c in registro.pesquisar("configuracoes")]
    assert "dimensionamento.pilares.processar" in [c.id for c in registro.pesquisar("pilares › processar")]


def test_textos_de_pesquisa_sao_unicos(registro):
    textos = [registro.texto_de_pesquisa(c) for c in registro.todos()]
    assert len(textos) == len(set(textos))


def test_ids_antigos_continuam_valendo(registro):
    chamadas = []
    registro.definir_acao("modelagem.viga", lambda: chamadas.append("viga"))
    for antigo, novo in APELIDOS.items():
        assert registro.obter(antigo).id == novo
    registro.executar("vigas.lancar")
    assert chamadas == ["viga"]
    assert normalizar(registro.obter("pilares.lancar").rotulo) == "pilar"


def test_atalhos_de_etapa_e_processar(registro):
    for n in range(1, 11):   # 10ª etapa (Protensão) em Ctrl+0, decisão de 07/11/2026
        assert QKeySequence(registro.atalho(f"etapa.{n}")).toString() == f"Ctrl+{n % 10}"
    assert registro.atalho("analise.processar") == "F5"


# --- janela ---------------------------------------------------------------------------
def test_barra_de_etapas_troca_o_ribbon(janela):
    barra = janela.barra_etapas
    # faixa horizontal na parte superior, abaixo da barra azul (ADR-0003 rev. 1, 07/11/2026)
    assert barra.orientation() == Qt.Orientation.Horizontal
    assert janela.toolBarArea(barra) == Qt.ToolBarArea.NoToolBarArea   # não é barra lateral
    assert barra.parent() is janela.barra_topo.parent()
    assert barra.mapTo(janela, barra.rect().topLeft()).y() < janela.ribbon.mapTo(janela, janela.ribbon.rect().topLeft()).y()
    assert [a.iconText() for a in barra.actions()] == [e.nome for e in ETAPAS]   # sem número (07/11/2026)
    for e in ETAPAS:
        janela.registro.executar(f"etapa.{e.numero}")
        assert janela.etapa_atual == e.numero
        assert janela.ribbon.nomes_das_abas() == [a for a in ABAS_POR_ETAPA[e.nome] if a not in ARRANJO] + ["Ver"]
        assert janela.acoes_etapa[e.numero].isChecked()
        assert sum(a.isChecked() for a in barra.actions()) == 1


def test_ctrl_numero_troca_etapa(janela, qtbot):
    janela.activateWindow()
    qtbot.keyClick(janela, Qt.Key.Key_5, Qt.KeyboardModifier.ControlModifier)
    assert janela.etapa_atual == 5
    assert janela.ribbon.nomes_das_abas()[0] == "Vigas"
    qtbot.keyClick(janela, Qt.Key.Key_0, Qt.KeyboardModifier.ControlModifier)   # 10ª etapa (rev. 3)
    assert janela.etapa_atual == 10


def test_todos_os_botoes_existem_em_qualquer_etapa(janela):
    """As páginas são montadas uma vez; o botão de uma etapa escondida continua acionável."""
    janela.trocar_etapa(8)
    chamadas = []
    janela.registro.definir_acao("modelagem.pilar", lambda: chamadas.append(1))
    janela.ribbon.botoes["modelagem.pilar"].click()
    assert chamadas == [1]


def test_menu_arquivo(janela):
    textos = [a.text() for a in janela.menu_arquivo.actions() if not a.isSeparator()]
    assert textos == ["Novo projeto", "Abrir projeto", "Salvar projeto", "Preferências", "Tema claro / escuro",
                      "Restaurar layout padrão", "Manual do Estructo", "Ajuda dos comandos", "Licença",   # F1 (D-640); Licença: D-920
                      "Sobre o Estructo"]
    assert janela.barra_topo.arquivo.menu() is janela.menu_arquivo


def test_processar_na_barra_superior_pede_projeto(janela):
    janela.barra_topo.processar.click()       # com projeto, passa pela consistência (tests/test_aba_modelo.py)
    assert "Crie ou abra um projeto" in janela.statusBar().currentMessage()
    assert "F5" in janela.barra_topo.processar.toolTip()


def _projeto() -> Projeto:
    e = Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"),
                                      Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
                                      Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[e])


def test_seletor_de_pavimento(janela):
    combo = janela.barra_topo.pavimento
    assert not combo.isEnabled() and janela.pavimento_atual is None
    projeto = _projeto()
    janela.definir_projeto(projeto)
    assert combo.isEnabled()
    # de cima para baixo, com a cota em m no formato brasileiro
    assert [combo.itemText(i) for i in range(combo.count())] == [
        "Cobertura  (26,04 m)", "Tipo  (3,00 m)", "Térreo  (0,00 m)"]
    combo.setCurrentIndex(1)
    tipo = projeto.edificios[0].pavimentos[1]
    assert janela.pavimento_atual == tipo.id
    # trocar de etapa e reconstruir a lista (após uma alteração) mantêm o pavimento
    janela.trocar_etapa(3)
    janela.atualizar_estado_do_projeto()
    assert janela.pavimento_atual == tipo.id and combo.currentIndex() == 1
    janela.definir_projeto(None)
    assert not combo.isEnabled() and janela.pavimento_atual is None


def test_atalho_salvo_com_id_antigo_e_migrado(qapp, tmp_path):
    cfg = QSettings(str(tmp_path / "m.ini"), QSettings.Format.IniFormat)
    cfg.setValue("atalhos/vigas.lancar", "Ctrl+Shift+B")
    r = RegistroComandos(cfg)
    assert r.atalho("modelagem.viga") == "Ctrl+Shift+B"
    assert not cfg.contains("atalhos/vigas.lancar")
