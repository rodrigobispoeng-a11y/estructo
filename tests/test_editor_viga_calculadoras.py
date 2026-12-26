"""Grupo «Calculadoras» do editor de armaduras de vigas (pedido do Eng. Rodrigo, 13/12/2026: as calculadoras
relacionadas de fácil acesso, como o grupo «Calculadoras» do editor de vigas do TQS V26; as calculadoras são as do
Estructo). O atalho abre a calculadora isolada com a seção da viga do detalhe: a V1 20 × 50 da fatia 1, C25."""
from __future__ import annotations

import pytest

from test_juntar_ferros import caso


@pytest.fixture
def editor(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    proj, ed, _ter, v = caso(q=20.0)
    j.definir_projeto(proj)
    j.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, j, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    return j, ed_j, v, ed


def test_grupo_calculadoras_no_ribbon_da_viga(editor):
    _j, ed_j, _v, _ed = editor
    for chave in ("editor.calc_viga", "editor.calc_flexao_composta"):
        assert chave in ed_j.ribbon.botoes
    assert "editor.calc_protendida" not in ed_j.ribbon.botoes          # só na viga protendida


def test_calculadora_de_viga_abre_com_a_secao(editor, qtbot):
    j, ed_j, v, ed = editor
    ed_j.ribbon.botoes["editor.calc_viga"].click()
    calc = j._calculadora_viga
    qtbot.addWidget(calc)
    assert calc.isVisible()
    assert (calc.bw.valor(), calc.h.valor()) == pytest.approx((v.b, v.h))
    assert float(calc.fck.currentData()) == pytest.approx(ed_j.fck_do_detalhe())
    assert not calc.secao_t.isChecked()


def test_flexao_composta_abre_com_a_secao(editor, qtbot):
    j, ed_j, v, _ed = editor
    ed_j.ribbon.botoes["editor.calc_flexao_composta"].click()
    jan = j._secao_obliqua
    qtbot.addWidget(jan)
    assert jan.forma.currentData() == "retangular"
    assert (jan.b.valor(), jan.h.valor()) == pytest.approx((v.b, v.h))


def test_furo_abre_com_a_secao_e_o_furo_no_meio_da_altura(editor, qtbot):
    j, ed_j, v, _ed = editor
    ed_j.ribbon.botoes["editor.calc_furo"].click()
    calc = j._calculadora_furo_viga
    qtbot.addWidget(calc)
    d = calc.resultado.dados
    assert (d.bw, d.h, d.fck) == pytest.approx((v.b, v.h, ed_j.fck_do_detalhe()))
    assert d.topo == pytest.approx(d.abaixo, abs=1e-3)


def test_sem_janela_principal_avisa():
    from estructo_ui.folha.edicao_documento import EdicaoDocumento
    assert set(EdicaoDocumento.CALCULADORAS_DA_VIGA) == {"viga", "flexao_composta", "furo", "protendida"}
