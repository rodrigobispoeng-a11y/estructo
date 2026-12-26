"""O editor de armaduras não fecha ao editar a armadura (pedido do Eng. Rodrigo, 24/11/2026 22h26 Cuiabá).

«A janela do editor está fechando ao fazer alterações nas armaduras»; «apagar um ferro fecha o editor e abre uma caixa
de diálogo pedindo se quer refazer o detalhe». O pedido ao modelo (aqui o Delete de uma barra da viga calculada) é
aplicado com a janela aberta, sem a pergunta, e o detalhe refeito entra na mesma janela.

Oráculo (caso de `test_juntar_ferros`, viga calculada com N2 = 2 ø 10 em cima, como em `test_ferro_inteligente_24_11`):
apagar o N2 tira as barras ø 10 de cima; a viga passa a ter 1 edição da armação. Um segundo Delete na mesma janela
(outra barra de cima, se houver) soma a 2ª edição, também sem fechar: o caso real repete a edição.
"""
from __future__ import annotations

import pytest


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _de_cima(doc):
    topo = doc.aplicacao["elevacao_topo"]
    return [o for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"
            and min(p[1] for p in o.ferro.pontos) > topo]


def _editor(janela, qtbot):
    """O editor como a janela principal o abre (`abrir_documento_do_projeto`), sem o exec() modal."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto

    from test_juntar_ferros import caso
    proj, ed, _ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    ed_j.gravar_para_trocar = lambda j: janela._gravar_ao_trocar_planta(ed, j)
    ed_j.aplicar_no_modelo = lambda j: janela.aplicar_no_editor(ed, j)
    qtbot.addWidget(ed_j)
    ed_j.show()
    return ed, v, doc, ed_j


def test_apagar_ferro_da_viga_nao_fecha_o_editor_nem_pergunta(janela, qtbot):
    ed, v, doc, ed_j = _editor(janela, qtbot)
    perguntas = []
    janela.confirmar_detalhar = lambda texto: perguntas.append(texto) or False   # recusaria, se perguntasse
    n2 = next(o for o in _de_cima(ed_j.vista.doc) if o.ferro.bitola == 10)
    assert ed_j.vista.ao_apagar([n2.id])
    qtbot.waitUntil(lambda: len(v.edicoes_armadura) == 1, timeout=20000)
    qtbot.wait(50)
    assert perguntas == []                                        # sem a caixa «Refazer ... pelo cálculo?»
    assert ed_j.isVisible() and ed_j.result() == 0               # a janela continua aberta
    assert ed_j.juntar_pedido is None                             # o OK depois não repete o pedido
    depois = next(d for d in ed.documentos if d.id == doc.id)
    assert ed_j.original is depois                                 # o detalhe refeito está na janela
    assert 10.0 not in [o.ferro.bitola for o in _de_cima(ed_j.vista.doc)]
    assert ed_j.campos_alterados() == {}

    # segunda edição na mesma janela: continua aberta e soma a edição na viga
    restantes = _de_cima(ed_j.vista.doc)
    if restantes:
        assert ed_j.vista.ao_apagar([restantes[0].id])
        qtbot.waitUntil(lambda: len(v.edicoes_armadura) == 2, timeout=20000)
        qtbot.wait(50)
        assert perguntas == [] and ed_j.isVisible() and ed_j.result() == 0


def test_abrir_documento_liga_a_aplicacao_na_mesma_janela(janela, qtbot, monkeypatch):
    """`abrir_documento_do_projeto` entrega ao editor quem aplica os pedidos (sem isso a janela fechava)."""
    from estructo_ui.folha import editor_documento as edm

    from test_juntar_ferros import caso
    proj, ed, _ter, _v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    vistos = []
    monkeypatch.setattr(edm.JanelaDocumentoProjeto, "exec",
                        lambda self: vistos.append(getattr(self, "aplicar_no_modelo", None)) or 0)
    janela.abrir_documento_do_projeto(ed, doc.id)
    assert vistos and callable(vistos[0])


def test_editor_solto_ainda_fecha_com_o_pedido(janela, qtbot):
    """Sem quem aplique (editor aberto fora da janela principal), o pedido fecha a janela como antes."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto

    from test_juntar_ferros import caso
    proj, ed, _ter, _v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    n2 = next(o for o in _de_cima(ed_j.vista.doc) if o.ferro.bitola == 10)
    assert ed_j.vista.ao_apagar([n2.id])
    assert ed_j.result() == ed_j.DialogCode.Accepted


def test_grampo_no_pilar_aplica_na_mesma_janela(janela, qtbot):
    """No pilar (caso de `test_grampo_editor_pilar`), «Adicionar grampo › todas» entra no pilar e o detalhe refeito
    fica na janela aberta, sem pergunta."""
    from test_grampo_editor_pilar import _editor as editor_pilar
    ed, p, doc, ed_j = editor_pilar(janela, qtbot)
    ed_j.gravar_para_trocar = lambda j: janela._gravar_ao_trocar_planta(ed, j)
    ed_j.aplicar_no_modelo = lambda j: janela.aplicar_no_editor(ed, j)
    ed_j.show()
    perguntas = []
    janela.confirmar_detalhar = lambda t: perguntas.append(t) or True
    ed_j.perguntar_modo_grampo = lambda: "todas"
    assert ed_j.adicionar_grampo()
    qtbot.waitUntil(lambda: bool(p.grampos_editor), timeout=60000)
    qtbot.wait(50)
    assert ed_j.isVisible() and ed_j.result() == 0 and ed_j.grampo_pedido is None
    assert ed_j.original is next(d for d in ed.documentos if d.id == ed_j.original.id)
    assert ed_j.campos_alterados() == {}
