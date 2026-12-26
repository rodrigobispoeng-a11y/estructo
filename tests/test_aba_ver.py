"""D.2M: aba Ver no estilo do Revit (interface do usuário, tema, vistas lado a lado, modelos de vista)."""
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QComboBox

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.navegador import Alvo, EditorEmConstrucao
from estructo_ui.ribbon import ABA_VER
from estructo_ui.tema import CORES, TEMAS, definir_tema, tema_atual


@pytest.fixture
def janela(qtbot, tmp_path):
    j = JanelaPrincipal(QSettings(str(tmp_path / "pref.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[
        Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])]))
    yield j
    definir_tema("claro")


def _modelador(janela):
    janela.abrir_editor(Alvo("Planta de formas", "Torre › Térreo", "Modelador estrutural", 2, "formas"))
    return janela.abas_centrais.currentWidget()


def test_aba_ver_tem_os_grupos_pedidos():
    """16/11/2026: o grupo Interface sai da Ver (que segue em todas as etapas) e vai para Ferramentas › Ferramentas."""
    from estructo_ui.ribbon import ETAPAS
    assert [g.nome for g in ABA_VER.grupos] == ["Janelas", "Vista", "Estilo do 3D", "Consultar"]      # IU.EX1: os estilos (25/12/2026)
    ids = {i.id for g in ABA_VER.grupos for i in g.itens}
    assert {"ver.lado_a_lado", "ver.parametros", "ver.vista3d_janela", "ver.chamada"} <= ids
    assert not {"janela.paineis", "ver.tema"} & ids
    ferramentas = next(a for e in ETAPAS for a in e.abas if a.nome == "Ferramentas")
    interface = next(g for g in ferramentas.grupos if g.nome == "Interface")
    assert [i.id for i in interface.itens] == ["janela.paineis", "ver.tema", "janela.restaurar_layout",
                                               "ver.minimizar_ribbon", "ver.area_maxima"]


def test_tema_e_layout_no_menu_arquivo(janela):
    textos = [a.text() for a in janela.menu_arquivo.actions() if a.text()]
    assert "Tema claro / escuro" in textos and "Restaurar layout padrão" in textos


def test_tema_escuro_troca_os_tokens_e_volta(janela):
    janela.registro.executar("ver.tema")
    assert tema_atual() == "escuro" and CORES.fundo_janela == TEMAS["escuro"].fundo_janela
    assert janela.configuracoes.value("interface/tema") == "escuro"
    janela.registro.executar("ver.tema")
    assert tema_atual() == "claro" and CORES.fundo_janela == TEMAS["claro"].fundo_janela


def test_vistas_lado_a_lado_no_modelador(janela):
    editor = _modelador(janela)
    assert isinstance(editor, EditorEmConstrucao) and list(editor.janelas) == ["Planta", "3D"]
    janela.definir_arranjo("Planta e elevação")
    assert list(editor.janelas) == ["Planta", "Elevação"]
    combo = editor.findChild(QComboBox, "modeloVista_Elevação")
    assert combo.currentText() == "Fôrmas"                 # a elevação abre com o modelo de fôrmas
    janela.definir_arranjo("Só planta")
    assert list(editor.janelas) == ["Planta"]
    assert janela.arranjo_modelador() == "Só planta"
    acoes = [a.text() for a in janela.menu_arranjo().actions() if a.isChecked()]
    assert acoes == ["Só planta"]


def test_estilo_por_janela(janela):
    editor = _modelador(janela)
    assert editor.janelas["Planta"].corpo.property("fundo") == "escuro"     # Modelagem: fundo escuro
    # 21/11/2026: a barra da janela da planta sobe para a linha de contexto da janela principal
    janela.findChild(QComboBox, "modeloVista_Planta").setCurrentText("Fôrmas")
    assert editor.modelo_por_janela["Planta"] == "Fôrmas"
    assert editor.janelas["Planta"].corpo.property("fundo") == "claro"
    assert editor.janelas["3D"].corpo.property("fundo") == "escuro"           # a outra janela não muda


def test_parametros_de_visualizacao_com_desfazer(janela, monkeypatch):
    from PySide6.QtWidgets import QDialog
    from estructo_ui.janelas.parametros_visualizacao import JanelaParametrosVisualizacao
    editor = _modelador(janela)

    def executar(self):
        self.lista.setCurrentRow(0)
        self.fundo.setCurrentText("Claro")
        self.duplicar()
        self.nome.setText("Minha vista")
        self.nome.textEdited.emit("Minha vista")
        assert self.barra.botao_aplicar.isEnabled()
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(JanelaParametrosVisualizacao, "exec", executar)
    janela.registro.executar("ver.parametros")
    nomes = [m.nome for m in janela.projeto.modelos_vista]
    assert nomes == ["Modelagem", "Fôrmas", "Verificação", "Minha vista"]
    assert janela.projeto.modelos_vista[0].fundo == "Claro"
    from PySide6.QtCore import QCoreApplication, QEvent
    for _ in range(2):                  # a janela antiga sai e, com ela, a barra dela na linha de contexto
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    combo = janela.findChild(QComboBox, "modeloVista_Planta")   # na linha de contexto (21/11/2026)
    assert [combo.itemText(i) for i in range(combo.count())][-1] == "Minha vista"
    combo.setCurrentText("Minha vista")
    assert not janela.pilha_desfazer.canUndo()   # MOD-21: configuração fica fora do Ctrl+Z
    janela.pilha_configuracoes.undo()
    assert len(janela.projeto.modelos_vista) == 3 and janela.projeto.modelos_vista[0].fundo == "Escuro"
    from PySide6.QtCore import QCoreApplication, QEvent
    for _ in range(2):                  # a janela antiga sai e, com ela, a barra dela na linha de contexto
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    combo = janela.findChild(QComboBox, "modeloVista_Planta")   # na linha de contexto (21/11/2026)             # revisão D.2M: a janela acompanha
    assert [combo.itemText(i) for i in range(combo.count())] == ["Modelagem", "Fôrmas", "Verificação"]
    assert combo.currentText() == "Modelagem" and editor.janelas["Planta"].corpo.property("fundo") == "escuro"
    janela.pilha_configuracoes.redo()
    from PySide6.QtCore import QCoreApplication, QEvent
    for _ in range(2):                  # a janela antiga sai e, com ela, a barra dela na linha de contexto
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    combo = janela.findChild(QComboBox, "modeloVista_Planta")   # na linha de contexto (21/11/2026)
    assert combo.count() == 4 and editor.janelas["Planta"].corpo.property("fundo") == "claro"


def test_janela_de_parametros_nao_deixa_nome_repetido(qtbot):
    from estructo_ui.janelas.parametros_visualizacao import JanelaParametrosVisualizacao
    j = JanelaParametrosVisualizacao(Projeto())
    qtbot.addWidget(j)
    j.lista.setCurrentRow(1)
    j.nome.setText("Modelagem")
    j.nome.textEdited.emit("Modelagem")
    assert not j.barra.botao_aplicar.isEnabled() and "repetido" in j.erros.text()


def test_icone_acompanha_o_tema(qtbot):
    from estructo_ui.tema.qt import icone

    def cor_media():
        # AB.1: «linha» só tem traço (o «pilar» ganhou o preenchimento claro dos dois tons, que escurece no escuro)
        img = icone("linha").pixmap(32, 32).toImage()
        pixels = [img.pixelColor(x, y) for x in range(32) for y in range(32) if img.pixelColor(x, y).alpha() > 200]
        return sum(p.lightness() for p in pixels) / len(pixels)
    claro = cor_media()
    definir_tema("escuro")
    try:
        assert cor_media() > claro + 100            # traço claro sobre fundo escuro
    finally:
        definir_tema("claro")
