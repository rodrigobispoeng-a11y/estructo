"""Barra de comando (pedido de 11/11/2026): o comando chamado aparece com o nome e o atalho, e a dica de como ele
funciona, em até três linhas. Todo comando tem dica. Item só de tela."""
from __future__ import annotations

from estructo_ui.dicas_comandos import DICAS, dica


def test_todo_comando_tem_dica_curta(qtbot):
    from estructo_ui.janela_principal import LINHAS_DICA, JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    extras = janela.dicas_extras()
    comandos = janela.registro.todos()
    assert len(comandos) > 200
    for c in comandos:
        texto = dica(c, extras)
        assert texto and len(texto) <= 330, c.id                  # cabe em três linhas na largura da barra
    assert set(DICAS) <= {c.id for c in comandos}                 # nenhuma dica de comando que não existe
    # 21/11/2026: a dica vem numa linha só, cortada; o texto inteiro fica na dica do mouse
    assert LINHAS_DICA == 1 and not janela.dica_comando.wordWrap()
    janela.mostrar_dica("ver.lado_a_lado")
    assert janela.dica_comando.toolTip() == janela.dica_comando.text()
    assert janela.barra_comando.parentWidget() is not None and janela.statusBar().isAncestorOf(janela.barra_comando)


def test_comando_chamado_mostra_nome_atalho_e_dica(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.registro.executar("ver.lado_a_lado")
    assert janela.nome_comando.text() == "Vistas lado a lado"
    assert "Dois cliques no vazio" in janela.dica_comando.text()
    janela.mostrar_dica("ver.plotagem")
    assert janela.nome_comando.text() == "Visualizar plotagem  (Ctrl+P)"
    janela.mostrar_dica("editar.mover", "Mover: clique o ponto inicial")
    assert janela.nome_comando.text() == "Mover  (F4)" and janela.dica_comando.text() == "clique o ponto inicial"
