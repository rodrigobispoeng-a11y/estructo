"""«Adicionar corte» no editor de armaduras da viga (pedido do Eng. Rodrigo, 23/11/2026): um clique ao longo da viga, a
letra seguinte sugerida (Enter confirma) ou um nome dado, e o corte entra ao lado dos existentes.

Caso: a viga biapoiada da fatia 1 (V1 20 × 50, 5 m). Em s = 1,00 m passam, em cima, o N1 2 ø16 (−0,07 a 1,27) e o
porta-estribos 2 ø10 (0,79 a 4,21): 4 barras; embaixo, o N3 2 ø16 (a viga toda) e o N4 1 ø16 (0,63 a 4,37): 3 barras.
"""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am

from test_fatia_viga_grelha import caso


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


@pytest.mark.parametrize("resposta, nome", [(None, "B"), ("X", "X")])
def test_adicionar_corte(janela, qtbot, resposta, nome):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo.vigas import processamento as pr
    proj, ed, ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    assert ed_j.isMaximized() or bool(ed_j.windowState() & ed_j.windowState().WindowMaximized)
    assert not ed_j.vista.grade_ligada                    # fundo sem o quadriculado por padrão
    assert "Adicionar corte" in ed_j.botoes and ed_j.proxima_letra_de_corte() == "B"
    sugerido = []
    ed_j.perguntar_nome_corte = lambda s: sugerido.append(s) or (resposta or s)
    ed_j.usar("Adicionar corte")
    topo = doc.aplicacao["elevacao_topo"]
    ed_j.vista.clicar_ponto((1.0, topo - 5.0))            # longe da viga: recusa
    assert ed_j.corte_pedido is None and "Clique sobre a viga" in ed_j.mensagem.text()
    ed_j.vista.clicar_ponto((1.0, topo - 0.25))
    assert sugerido == ["B"] and ed_j.corte_pedido == {"s": 1.0, "nome": nome}
    janela.confirmar_detalhar = lambda texto: True
    assert janela.adicionar_corte_na_viga(ed, doc, ed_j.corte_pedido)
    assert v.cortes_extras == [{"s": 1.0, "nome": nome}]
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "Corte A" in textos and f"Corte {nome}" in textos
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    c = next(c for c in am.cortes(vp.armacao, vp.dimensionamento) if c.secao == am.CORTE_PEDIDO)
    assert c.rotulo == f"{nome}-{nome}" and c.s == 1.0
    assert sum(1 for b in c.barras if b.y > c.h / 2) == 4 and sum(1 for b in c.barras if b.y < c.h / 2) == 3
