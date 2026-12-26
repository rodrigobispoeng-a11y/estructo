"""Pedido do Eng. Rodrigo (23/11/2026 10h56): «editor gráfico de vigas ainda aparece em construção». A pasta de um tipo
de elemento abre o editor de armaduras no primeiro detalhe dela; sem detalhe, a barra diz como gerar (sem aba vazia)."""
from __future__ import annotations

from estructo.modelo import Obra, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.navegador import Alvo, EditorEmConstrucao
from tools.exemplo_3d import edificio_exemplo


def test_pasta_sem_detalhe_nao_abre_aba_em_construcao(qtbot):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    abas = janela.abas_centrais.count()
    janela.abrir_editor(Alvo("Vigas", "X › Térreo", "Editor gráfico de vigas", 6, "vigas"))
    assert janela.abas_centrais.count() == abas
    assert not any(isinstance(janela.abas_centrais.widget(i), EditorEmConstrucao)
                   and janela.abas_centrais.widget(i).alvo.editor.startswith("Editor gráfico")
                   for i in range(janela.abas_centrais.count()))
    assert "Detalhar elementos" in janela.statusBar().currentMessage()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_pasta_com_detalhe_abre_o_primeiro(qtbot, monkeypatch):
    from estructo.desenho import arvore_detalhes as ad
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    pav = ed.pavimentos[0]

    class Item:
        def data(self):
            return ("grupo", ed.id, pav.id, "vigas")
    janela._item_da_pasta = Item()
    monkeypatch.setattr("estructo_ui.janela_principal.shiboken6.isValid", lambda *_: True)
    pedidos = []
    monkeypatch.setattr(ad, "detalhes_da_pasta", lambda e, pasta, p: pedidos.append((pasta, p)) or [
        ad.Detalhe("D1", "V1", "", "", False, "", False), ad.Detalhe("D2", "V2", "", "", False, "", False)])
    abertos = []
    monkeypatch.setattr(janela, "abrir_detalhe", abertos.append)
    assert janela.abrir_editor_da_pasta(Alvo("Vigas", "X", "Editor gráfico de vigas", 6, "vigas"))
    assert pedidos == [("vigas", pav.id)] and abertos == ["D1"]
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_botao_armaduras_abre_o_detalhe_do_elemento_escolhido(qtbot, monkeypatch):
    """Pedido de 23/11/2026 («deixe liberado os editores de armadura para todos os elementos»): Armaduras › Armaduras
    com um elemento escolhido abre o detalhe dele; sem detalhe, o Detalhar elementos do tipo roda antes."""
    from estructo.desenho.documento import DocumentoDesenho
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    assert janela.registro.implementado("detalhamento.armaduras")         # o botão deixa de ficar cinza
    p = ed.pilares[0]
    pedidos, abertos = [], []

    def detalhar(tipos):
        pedidos.append(tipos)
        ed.documentos.append(DocumentoDesenho(tipo="armadura", nome=f"{p.nome}=P99"))
    monkeypatch.setattr(janela, "detalhar_elementos", detalhar)
    monkeypatch.setattr(janela, "_do_processamento", lambda *_: object())      # R.16: os pilares já dimensionados
    monkeypatch.setattr(janela, "abrir_detalhe", abertos.append)
    monkeypatch.setattr(janela, "_edificio_de_trabalho", lambda: ed)
    janela._selecao_3d = frozenset({p.id})
    assert janela.abrir_armaduras_da_selecao()
    assert pedidos == [["pilares"]] and abertos == [ed.documentos[-1].id]
    assert janela.abrir_armaduras_da_selecao() and pedidos == [["pilares"]]   # já tem: abre sem refazer
    janela._selecao_3d = frozenset()
    assert not janela.abrir_armaduras_da_selecao()
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
