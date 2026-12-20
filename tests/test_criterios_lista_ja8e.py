"""JA.8e (19/12/2026): a Central de critérios abre na vista de cartões sem montar a tabela de todos os critérios; a
tabela é refeita quando a vista Tabela aparece ou quando alguém lê `lista`. Oráculo: a janela com a vista Tabela à
mostra desde o começo (refaz a tabela a cada atualização, como antes): mesmas células depois das mesmas edições."""
from estructo.criterios import CATALOGO
from estructo.modelo import Projeto
from estructo_ui.janelas.criterios import TABELA, JanelaCriterios


def _celulas(j):
    t = j.lista
    return [[t.item(r, c).text() if t.item(r, c) else None for c in range(t.columnCount())] for r in range(t.rowCount())]


def test_tabela_preguicosa_igual_a_refeita_a_cada_edicao(qtbot):
    cartoes, tabela = JanelaCriterios(Projeto()), JanelaCriterios(Projeto())
    qtbot.addWidget(cartoes); qtbot.addWidget(tabela)
    tabela.show(); tabela.mostrar_vista(TABELA)
    assert cartoes._lista_suja and cartoes._lista.item(0, 1) is None        # não montada ao abrir nos cartões
    chave = next(d.chave for d in CATALOGO if d.tipo == "número")
    for j in (cartoes, tabela):
        j.definir_valor_projeto(chave, CATALOGO[[d.chave for d in CATALOGO].index(chave)].padrao * 2)
    assert not tabela._lista_suja                                           # à mostra: refeita na hora
    assert _celulas(cartoes) == _celulas(tabela)
    assert not cartoes._lista_suja


def test_mostrar_a_vista_tabela_monta(qtbot):
    j = JanelaCriterios(Projeto())
    qtbot.addWidget(j)
    j.mostrar_vista(TABELA)
    assert not j._lista_suja and j._lista.item(0, 0) is not None
