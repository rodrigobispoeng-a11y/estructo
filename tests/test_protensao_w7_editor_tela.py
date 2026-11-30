"""W.7 (23/11/2026): aba «Protensão» no editor de armaduras da viga protendida (pedido do Eng. Rodrigo, 23/11/2026):
as ferramentas de cabos do VigaCalc no ribbon; o clique vira a ação do app, gravada na viga (desfazer) e o detalhe se
refaz pelo cálculo com ela."""
from __future__ import annotations

import pytest

from estructo.protensao import editor as ped

from test_protensao_w1_processamento import _caso


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _abrir(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, ter, v = _caso()
    v.b = 0.35
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    return proj, ed, v, doc, ed_j


def test_aba_protensao_e_eixo_gravado_na_viga(janela, qtbot):
    proj, ed, v, doc, ed_j = _abrir(janela, qtbot)
    assert "editor.prot_eixo" in ed_j.ribbon.botoes and "Protensão: Eixo" in ed_j.botoes
    assert ed_j.ribbon.tabText(ed_j.ribbon.currentIndex()) == "Protensão"         # abre na aba dos cabos
    info = ped.info_do_documento(doc)
    ed_j.usar("Protensão: Eixo")
    ed_j.vista.clicar_ponto(ped.para_m(info, -300.0, 30.0))         # fora da viga: recusa
    assert ed_j.protensao_pedido is None and "ao longo da viga" in ed_j.mensagem.text()
    ed_j.usar("Protensão: Eixo")
    ed_j.vista.clicar_ponto(ped.para_m(info, 250.0, 30.0))
    assert ed_j.protensao_pedido == {"tipo": "eixo", "x": 250.0}
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_protensao(ed, doc, ed_j.protensao_pedido)
    assert v.protensao_ajustes == {"eixos_extras": [250.0]}
    novo = ped.info_do_documento(next(d for d in ed.documentos if d.id == doc.id))
    assert any(abs(e["x"] - 250.0) < 0.5 and e["extra"] for e in novo["objetos"]["eixos"])


def test_elevacao_do_cabo_refaz_o_calculo(janela, qtbot):
    proj, ed, v, doc, ed_j = _abrir(janela, qtbot)
    info = ped.info_do_documento(doc)
    ed_j.usar("Protensão: Elevação do cabo")
    ed_j.vista.clicar_ponto(ped.para_m(info, 515.0, 8.0))
    assert ed_j.protensao_pedido is None                                  # falta a nova altura
    ed_j.vista.clicar_ponto(ped.para_m(info, 515.0, 12.0))
    assert ed_j.protensao_pedido["edicao"] == ["ponto", pytest.approx(5.0), 12.0]
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_protensao(ed, doc, ed_j.protensao_pedido)
    assert v.cabo_edicoes == [["ponto", pytest.approx(5.0), 12.0]]
    novo = ped.info_do_documento(next(d for d in ed.documentos if d.id == doc.id))
    assert novo["cabo_edicoes"] == [["ponto", pytest.approx(5.0), 12.0]]
