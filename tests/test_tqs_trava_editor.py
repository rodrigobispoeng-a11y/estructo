"""T.5N2b: a armadura importada do TQS fica travada no editor de armaduras da viga (pedido do Eng. Rodrigo, 24/11/2026).

Com `Viga.armadura_tqs` preenchida, as ferramentas que mudam ferros (ribbon, duplo clique, duplicar) só mostram o aviso;
«Liberar armadura do TQS» apaga a armadura importada (comando `alterar`, com desfazer) e o detalhe volta à armação
calculada pelo Estructo.
"""
from __future__ import annotations

from test_faixa_estribos_viga import janela  # noqa: F401 (fixture)
from test_tqs_armadura_vigas import DADOS


def _editor_tqs(janela, qtbot):  # noqa: F811
    from test_fatia_viga_grelha import caso

    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, _ter, v = caso(q=20.0)
    v.armadura_tqs = DADOS
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    return ed, v, doc, ed_j


def test_ferramentas_travadas_com_aviso(janela, qtbot):  # noqa: F811
    _ed, _v, _doc, ed_j = _editor_tqs(janela, qtbot)
    assert "importada do TQS" in ed_j.mensagem.text()
    ed_j.mensagem.setText("")
    assert ed_j.usar("Juntar ferros") is False
    assert "travada" in ed_j.mensagem.text()
    ed_j.mensagem.setText("")
    ed_j._acionar("Viga.faixa_estribos", {})
    assert "travada" in ed_j.mensagem.text()
    assert ed_j.liberar_tqs_pedido is False


def test_liberar_volta_a_armacao_calculada(janela, qtbot):  # noqa: F811
    ed, v, doc, ed_j = _editor_tqs(janela, qtbot)
    ed_j._acionar("Viga.liberar_tqs", {})
    assert ed_j.liberar_tqs_pedido is True
    janela.confirmar_detalhar = lambda texto: True
    assert janela.liberar_armadura_tqs(ed, doc)
    assert v.armadura_tqs == {}
    janela.pilha_desfazer.undo()                          # desfaz o detalhe refeito
    janela.pilha_desfazer.undo()                          # e a liberação: a armadura do TQS volta
    assert any(x.armadura_tqs == DADOS for p in ed.pavimentos for x in p.vigas)


def test_sem_armadura_do_tqs_nada_travado(janela, qtbot):  # noqa: F811
    from test_faixa_estribos_viga import _editor
    _ed, _v, _doc, ed_j = _editor(janela, qtbot)
    assert "TQS" not in ed_j.mensagem.text()
    assert ed_j.liberar_tqs() is False
    assert ed_j.usar("Faixa de estribos") is True


def test_botoes_do_tqs_acompanham_o_detalhe_da_janela(janela, qtbot):  # noqa: F811
    """MA.4: «Tornar editável» e «Liberar armadura do TQS» só no detalhe importado, também ao trocar de detalhe na mesma
    janela (setas «Detalhe»), do calculado para o importado e de volta."""
    from test_faixa_estribos_viga import _editor
    from estructo_ui.folha.edicao_documento import BOTOES_DO_TQS
    _ed, v, doc, ed_j = _editor(janela, qtbot)

    def a_vista():
        return {id_ for id_ in BOTOES_DO_TQS if not ed_j.ribbon.botoes[id_].isHidden()}
    assert a_vista() == set()
    v.armadura_tqs = DADOS
    ed_j.trocar_documento(doc)
    assert a_vista() == set(BOTOES_DO_TQS)
    v.armadura_tqs = {}
    ed_j.trocar_documento(doc)
    assert a_vista() == set()


def test_botoes_do_tqs_a_vista_ao_abrir_o_importado(janela, qtbot):  # noqa: F811
    _ed, _v, _doc, ed_j = _editor_tqs(janela, qtbot)
    assert not ed_j.ribbon.botoes["editor.tornar_editavel_tqs"].isHidden()
    assert not ed_j.ribbon.botoes["editor.liberar_tqs"].isHidden()
