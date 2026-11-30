"""Pedido do Eng. Rodrigo (23/11/2026 10h55): no botão direito do nó do projeto, «Fechar projeto»."""
from __future__ import annotations

from estructo.modelo import Obra, Projeto
from estructo_ui.janela_principal import SEM_PROJETO, JanelaPrincipal
from tools.exemplo_3d import edificio_exemplo


def test_fechar_projeto_deixa_a_janela_sem_projeto(qtbot, monkeypatch):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[edificio_exemplo()]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    assert janela.abas_centrais.count() > 1
    perguntas = []
    monkeypatch.setattr(janela, "pode_descartar_alteracoes", lambda: perguntas.append(1) or True)
    assert janela.fechar_projeto()
    assert perguntas and janela.projeto is None and janela.abas_centrais.count() == 1
    assert janela.item_projeto.text() == SEM_PROJETO
    assert not janela.fechar_projeto()             # sem projeto: nada a fechar
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_cancelar_mantem_o_projeto(qtbot, monkeypatch):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[edificio_exemplo()]))
    monkeypatch.setattr(janela, "pode_descartar_alteracoes", lambda: False)
    assert not janela.fechar_projeto() and janela.projeto is not None
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
