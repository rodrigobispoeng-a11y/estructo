"""«Armadura lateral» no editor de armaduras da viga (pedido do Eng. Rodrigo, 23/11/2026): ponto inicial e final,
bitola, espaçamento acima e abaixo do CG e dobra nas pontas; o duplo clique na barra edita os mesmos dados.

Caso: a viga biapoiada da fatia 1 (V1 20 × 50, 5 m, c = 3 cm, estribo ø5). À mão (D-515):
- camada extrema a c + φt = 3,5 cm das faces; zona de cada lado do CG = 50/2 − 3,5 − 2 = 19,5 cm;
- acima, s = 10: n = ⌊19,5/10 + ½⌋ = 2, barras a 25 + 5 = 30 e 25 + 15 = 40 cm da face de baixo;
- abaixo, s = 8: n = ⌊19,5/8 + ½⌋ = ⌊2,94⌋ = 2, barras a 25 − 4 = 21 e 25 − 12 = 13 cm;
- 4 por face, 8 barras; φ8 com dobra: ponta reta 8φ = 6,4 → 7 cm (9.4.2.3, arredondada para cima).
"""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import juncao

from test_faixa_estribos_viga import _editor, janela  # noqa: F401 (fixture)
from test_juntar_ferros import _processado

PEDIDO = {"modo": "armadura_lateral", "s0": 1.0, "s1": 4.0, "phi": 8.0, "s_acima": 10.0, "s_abaixo": 8.0,
          "dobra_e": True, "dobra_d": False}


def test_posicoes_a_partir_do_cg():
    assert juncao.posicoes_lateral(50.0, 3.5, 10.0, 8.0) == pytest.approx([13.0, 21.0, 30.0, 40.0])
    assert juncao.perna_lateral(8.0) == 7.0


def test_armadura_lateral_no_trecho():
    vp = _processado()
    pv = vp.dimensionamento.parametros
    assert (pv.cobrimento, pv.phi_estribo) == (pytest.approx(0.03), pytest.approx(5.0))
    arm, avisos = juncao.aplicar(vp.armacao, vp.dimensionamento, [PEDIDO])
    assert avisos == []
    pele = [b for b in arm.barras if b.face == am.PELE]
    assert len(pele) == 1
    b = pele[0]
    assert (b.qtd, b.phi, b.s0, b.s1, b.gancho_e, b.gancho_d) == (8, 8.0, 1.0, 4.0, 7.0, 0.0)
    assert (b.s_acima, b.s_abaixo) == (10.0, 8.0)


def test_trecho_que_nao_cabe_vira_aviso():
    vp = _processado()
    arm, avisos = juncao.aplicar(vp.armacao, vp.dimensionamento, [{**PEDIDO, "s_acima": 0.0}])
    assert len(avisos) == 1 and "Armadura lateral" in avisos[0]


def test_ferramenta_dois_pontos_e_duplo_clique(janela, qtbot):  # noqa: F811
    ed, v, doc, ed_j = _editor(janela, qtbot)
    assert "Armadura lateral" in ed_j.botoes
    topo = doc.aplicacao["elevacao_topo"]
    ed_j.perguntar_lateral = lambda atual: {"phi": 8.0, "s_acima": 10.0, "s_abaixo": 8.0, "dobra_e": True,
                                            "dobra_d": False}
    ed_j.usar("Armadura lateral")
    ed_j.vista.clicar_ponto((4.0, topo - 0.25))
    ed_j.vista.clicar_ponto((1.0, topo - 0.25))
    assert ed_j.juntar_pedido == PEDIDO
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, ed_j.juntar_pedido)
    assert v.edicoes_armadura == [PEDIDO]
    pele = doc.aplicacao["pele"]
    assert len(pele) == 1 and pele[0]["n_face"] == 4
    # duplo clique na barra da pele: os dados dela na janela e a edição vale para o trecho dela
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    ed2 = JanelaDocumentoProjeto(doc, janela, projeto=ed_j.projeto, edificio=ed)
    qtbot.addWidget(ed2)
    vistos = []
    ed2.perguntar_lateral = lambda atual: vistos.append(dict(atual)) or {**atual, "phi": 10.0, "dobra_e": False}
    o = next(x for x in doc.objetos if x.ferro is not None and x.ferro.marca == pele[0]["marca"])
    assert ed2.editar_forma_ferro(o.id)
    assert vistos and vistos[0]["s_acima"] == 10.0
    assert ed2.juntar_pedido == {**PEDIDO, "phi": 10.0, "dobra_e": False}


def test_costela_ciano_tracejada_na_tela_e_preta_tracejada_na_plotagem():
    """Pedido de 22/11/2026: a 2ª linha da armadura lateral tracejada e preta na plotagem; na tela, ciano e tracejada."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.desenho import cores_tela as ct
    from estructo.desenho import esquema_plotagem as ep
    from estructo.desenho.saida_folha import LINHA_TQS_LONGA, tipo_de_linha_do_nivel
    nome = dict(vd.NIVEIS)[vd.N_COSTELA]
    assert ct.aci_na_tela("viga", nome, "linha") == ct.CIANO and ct.tracejado_na_tela("viga", nome, "linha")
    assert tipo_de_linha_do_nivel(nome) == LINHA_TQS_LONGA
    assert ep.padrao().pena_impressa(vd.N_COSTELA).cor == "#000000"
