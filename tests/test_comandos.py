"""B.4: registro de comandos, pesquisa, atalhos configuráveis e desfazer por comando."""
import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QUndoStack

from estructo_ui.comandos import ConflitoDeAtalho, RegistroComandos, normalizar
from estructo_ui.desfazer import AlterarValor, novo_gesto
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import ABAS


@pytest.fixture
def configuracoes(tmp_path):
    return QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def registro(qapp, configuracoes):
    return RegistroComandos(configuracoes)


def test_todo_botao_do_ribbon_esta_no_registro(registro):
    from estructo_ui.ribbon import COMANDOS_EM_VARIAS_ABAS
    for aba in ABAS:
        for grupo in aba.grupos:
            for item in grupo.itens:
                c = registro.obter(item.id)
                if item.id in aba.copias:                 # IU.RM1: repetido na aba da estrutura metálica
                    assert c.aba != aba.nome and c.rotulo == item.rotulo
                    continue
                if item.id in COMANDOS_EM_VARIAS_ABAS and aba.nome != "Modelo":
                    assert (c.aba, c.grupo, c.rotulo) == ("Modelo", "Modificar", item.rotulo)   # 07/12/2026: repetido
                    continue
                assert (c.aba, c.grupo, c.rotulo) == (aba.nome, grupo.nome, item.rotulo)


def test_comando_inexistente_falha_alto(registro):
    with pytest.raises(KeyError):
        registro.executar("nao.existe")


def test_sem_acao_avisa_em_construcao(registro, qtbot):
    with qtbot.waitSignal(registro.emConstrucao) as sinal:
        registro.executar("modelagem.viga")
    assert sinal.args == ["modelagem.viga"]


def test_executa_acao_registrada(registro):
    chamadas = []
    registro.definir_acao("modelagem.pilar", lambda: chamadas.append(1))
    registro.executar("modelagem.pilar")
    assert chamadas == [1]


def test_normalizar_tira_acento_e_caixa():
    assert normalizar("Análise Consistência") == "analise consistencia"


def test_pesquisa_sem_acento_e_prefixo_primeiro(registro):
    nomes = [c.rotulo for c in registro.pesquisar("carga")]
    assert nomes[:8] == ["Carga distribuída", "Carga em barra", "Carga em nó", "Carga em plano", "Carga em região da laje",
                         "Carga em trecho de viga", "Carga móvel", "Carga pontual"]   # prefixo primeiro, em ordem
    assert "Cargas" in nomes
    assert [c.id for c in registro.pesquisar("consistencia")][0] == "modelagem.consistencia"   # o grupo também casa
    assert registro.pesquisar("   ") == []


def test_atalhos_padrao_sem_conflito(registro):
    from PySide6.QtGui import QKeySequence
    efetivos = [QKeySequence(registro.atalho(c.id)).toString() for c in registro.todos() if registro.atalho(c.id)]
    assert len(efetivos) == len(set(efetivos))
    assert registro.atalho("editar.desfazer") == "Ctrl+Z"


def test_atalho_configuravel_persiste(qapp, configuracoes):
    r = RegistroComandos(configuracoes)
    r.definir_atalho("modelagem.viga", "Ctrl+Alt+V")          # Ctrl+Shift+V é da verificação desde o J.14b
    assert RegistroComandos(configuracoes).atalho("modelagem.viga") == "Ctrl+Alt+V"
    r.restaurar_atalhos_padrao()
    assert RegistroComandos(configuracoes).atalho("modelagem.viga") == "V"


def test_atalho_em_conflito_e_recusado(registro):
    with pytest.raises(ConflitoDeAtalho, match="Desfazer"):
        registro.definir_atalho("modelagem.viga", "Ctrl+Z")


def test_qaction_usa_atalho_e_executa(registro, qapp):
    from PySide6.QtCore import QObject
    pai = QObject()
    chamadas = []
    registro.definir_acao("projeto.salvar", lambda: chamadas.append("s"))
    acao = registro.qaction("projeto.salvar", pai)
    assert acao.shortcut().toString() == "Ctrl+S"
    acao.trigger()
    assert chamadas == ["s"]
    registro.definir_atalho("projeto.salvar", "Ctrl+Alt+S")
    assert acao.shortcut().toString() == "Ctrl+Alt+S"


class _Alvo:
    valor = 0.0


def _alterar(pilha, alvo, novo, gesto=None):
    pilha.push(AlterarValor("mover", "p1", lambda: alvo.valor, lambda v: setattr(alvo, "valor", v), novo, gesto))


def test_cada_comando_e_um_desfazer(qapp):
    pilha, alvo = QUndoStack(), _Alvo()
    _alterar(pilha, alvo, 1.0)
    _alterar(pilha, alvo, 2.0)
    pilha.undo()
    assert alvo.valor == 1.0
    pilha.undo()
    assert alvo.valor == 0.0
    pilha.redo()
    assert alvo.valor == 1.0


def test_arrastar_continuo_e_um_so_desfazer(qapp):
    pilha, alvo = QUndoStack(), _Alvo()
    gesto = novo_gesto()
    for passo in range(1, 11):
        _alterar(pilha, alvo, passo * 0.5, gesto)
    assert alvo.valor == 5.0
    assert pilha.count() == 1
    pilha.undo()
    assert alvo.valor == 0.0
    outro = novo_gesto()
    _alterar(pilha, alvo, 7.0, outro)
    _alterar(pilha, alvo, 8.0, novo_gesto())
    assert pilha.count() == 2


def test_janela_liga_desfazer_e_pesquisa(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    desfazer = j.barra_topo.botoes["editar.desfazer"]
    assert not desfazer.isEnabled()
    alvo = _Alvo()
    _alterar(j.pilha_desfazer, alvo, 3.0)
    assert desfazer.isEnabled()
    desfazer.click()
    assert alvo.valor == 0.0
    # pesquisa: texto livre executa o primeiro achado
    j.barra_topo.pesquisa.setText("restaurar layout")
    j.painel_projeto.hide()
    j._executar_da_pesquisa(j.barra_topo.pesquisa.text())
    assert j.painel_projeto.isVisible()
    assert j.barra_topo.pesquisa.text() == ""
    j._executar_da_pesquisa("xyzzy")
    assert "Nenhum comando" in j.statusBar().currentMessage()


def test_atalho_de_uma_tecla_so_vale_nas_vistas(qtbot):
    from PySide6.QtCore import Qt
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    viga = j.registro.qaction("modelagem.viga", j)
    salvar = j.registro.qaction("projeto.salvar", j)
    assert viga.shortcutContext() == Qt.ShortcutContext.WidgetWithChildrenShortcut
    assert viga in j.centralWidget().actions() and viga not in j.actions()
    assert salvar in j.actions()
