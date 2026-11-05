"""D.3: defeitos achados ao preparar o aceite da interface.

C1 — a pesquisa de comandos não mostrava a lista de sugestões (modelo do QCompleter recolhido pelo
Python) e o filtro do completador não ignorava acento, ao contrário do Enter.
V7 — o botão de fechar dos painéis ficava sem ícone (`titlebar-close-icon: none` no tema).
C2 — "Dados do projeto completos" / "Tudo certo" mesmo com avisos.
"""
import gc

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDockWidget, QStyle

from estructo.modelo import AVISO, ERRO, Obra, Projeto, novo_edificio, validar
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janela_principal_util import situacao_dos_dados
from estructo_ui.janelas.projeto import AssistenteNovoProjeto
from estructo_ui.tema import folha_de_estilo


def _janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _digitar(j, texto):
    """Como o usuário: foco no campo e teclas (só ASCII: o keyClicks do QtTest não aceita acento)."""
    campo = j.barra_topo.pesquisa
    campo.setFocus()
    campo.clear()
    for letra in texto:
        campo.setText(campo.text() + letra)
        campo.textEdited.emit(campo.text())


def _lista(j) -> list[str]:
    m = j.completador.completionModel()
    return [m.index(i, 0).data() for i in range(m.rowCount())]


# --- C1: lista de sugestões --------------------------------------------------------------------
def test_modelo_da_pesquisa_tem_dono_e_sobrevive_ao_coletor(qtbot):
    j = _janela(qtbot)
    gc.collect()
    assert j.completador.model() is j.modelo_pesquisa
    assert j.modelo_pesquisa.parent() is j


def test_lista_de_sugestoes_aparece_e_ignora_acento(qtbot):
    j = _janela(qtbot)
    _digitar(j, "criterios")                       # sem acento acha "Critérios"
    assert j.completador.popup().isVisible()
    lista = _lista(j)
    esperado = [j.registro.texto_de_pesquisa(c) for c in j.registro.pesquisar("criterios")]
    assert lista == esperado and lista
    assert lista[0].startswith("Critérios")         # prefixo primeiro, como no Enter
    _digitar(j, "analise")
    assert any(t.startswith("Análise") or "— Análise" in t for t in _lista(j))


def test_lista_e_enter_concordam_no_primeiro_comando(qtbot):
    j = _janela(qtbot)
    _digitar(j, "consistencia")
    primeiro = _lista(j)[0]
    assert j._texto_para_comando[primeiro] == j.registro.pesquisar("consistencia")[0].id


def test_sem_achado_esconde_a_lista(qtbot):
    j = _janela(qtbot)
    _digitar(j, "crit")
    assert j.completador.popup().isVisible()
    _digitar(j, "xyzzy")
    assert not j.completador.popup().isVisible()
    assert _lista(j) == []


def test_escolher_na_lista_executa_o_comando_uma_vez(qtbot):
    j = _janela(qtbot)
    executados = []
    j.registro.emConstrucao.connect(executados.append)
    _digitar(j, "consistencia")
    popup = j.completador.popup()
    popup.setCurrentIndex(j.completador.completionModel().index(0, 0))
    qtbot.keyClick(popup, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert executados == ["modelagem.consistencia"]   # uma vez só (lista + Enter não repetem)
    assert j.barra_topo.pesquisa.text() == ""
    assert not popup.isVisible()


def test_digitar_e_enter_com_a_lista_aberta_executa_uma_vez(qtbot):
    j = _janela(qtbot)
    executados = []
    j.registro.emConstrucao.connect(executados.append)
    _digitar(j, "consistencia")
    assert j.completador.popup().isVisible()
    qtbot.keyClick(j.completador.popup(), Qt.Key.Key_Return)
    QApplication.processEvents()
    assert executados == ["modelagem.consistencia"]


def test_enter_sem_lista_continua_executando(qtbot):
    j = _janela(qtbot)
    executados = []
    j.registro.emConstrucao.connect(executados.append)
    j.barra_topo.pesquisa.setFocus()
    j.barra_topo.pesquisa.setText("consistencia")
    qtbot.keyClick(j.barra_topo.pesquisa, Qt.Key.Key_Return)
    assert executados == ["modelagem.consistencia"]


# --- V7: botão de fechar dos painéis ------------------------------------------------------------
def test_tema_da_icone_proprio_ao_fechar_e_destacar_painel():
    qss = folha_de_estilo()
    assert "titlebar-close-icon: none" not in qss
    assert 'titlebar-close-icon: url("' in qss and "fechar.svg" in qss
    assert 'titlebar-normal-icon: url("' in qss and "janela.svg" in qss


def test_painel_tem_botao_de_fechar_visivel_com_icone(qtbot):
    j = _janela(qtbot)
    for dock in j.paineis():
        assert dock.features() & QDockWidget.DockWidgetFeature.DockWidgetClosable
        icone_fechar = dock.style().standardIcon(QStyle.StandardPixmap.SP_TitleBarCloseButton, None, dock)
        assert not icone_fechar.isNull()
        imagem = icone_fechar.pixmap(16, 16).toImage()
        # o ícone tem traço desenhado (não é transparente)
        assert any(imagem.pixelColor(x, y).alpha() > 0 for x in range(16) for y in range(16))


# --- C2: completo com avisos ------------------------------------------------------------------
class _P:
    def __init__(self, severidade):
        self.severidade = severidade


def test_situacao_dos_dados_conta_avisos():
    assert situacao_dos_dados([]) == ("ok", "Dados do projeto completos")
    assert situacao_dos_dados([_P(AVISO), _P(AVISO)]) == (
        "aviso", "Dados do projeto completos, com 2 aviso(s) em Ocorrências")
    assert situacao_dos_dados([_P(ERRO), _P(AVISO)]) == (
        "aviso", "Projeto incompleto • 1 pendência(s) e 1 aviso(s) em Ocorrências")
    assert situacao_dos_dados([_P(ERRO)]) == ("aviso", "Projeto incompleto • 1 pendência(s) em Ocorrências")


def _projeto_so_com_avisos() -> Projeto:
    p = Projeto(obra=Obra("Obra com avisos", autores=["Eng. Rodrigo"]), edificios=[novo_edificio("Torre")])
    problemas = validar(p)
    assert problemas and all(x.severidade == AVISO for x in problemas), problemas
    return p


def test_barra_de_estado_diz_completo_com_avisos(qtbot):
    j = _janela(qtbot)
    p = _projeto_so_com_avisos()
    n = len(validar(p))
    j.definir_projeto(p)
    assert j.texto_estado.text() == f"Dados do projeto completos, com {n} aviso(s) em Ocorrências"
    assert j.lista_ocorrencias.count() == n


def test_resumo_do_assistente_nao_diz_tudo_certo_com_avisos(qtbot):
    a = AssistenteNovoProjeto()
    qtbot.addWidget(a)
    a.show()
    a.obra.setText("Obra com avisos")
    a.autores.setText("Eng. Rodrigo")
    for _ in range(3):
        a.next()
    problemas = validar(a.projeto())
    avisos = sum(x.severidade == AVISO for x in problemas)
    assert avisos and not any(x.severidade == ERRO for x in problemas)
    assert "Tudo certo" not in a.resumo.text()
    assert "confira os avisos" in a.resumo.text()
    assert a.situacao.text() == f"Dados do projeto completos, com {avisos} aviso(s)"
    assert not a.simbolo_situacao.pixmap().isNull()
