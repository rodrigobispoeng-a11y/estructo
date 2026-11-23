"""«Adicionar grampo» no editor de armaduras do pilar (pedido do Eng. Rodrigo, 22/11/2026): em todas as barras da
seção menos as de canto, ou à mão, escolhendo duas barras de faces opostas (só de dois em dois; recusa mais de dois e
barras da mesma face).

Oráculos à mão (c = 2,5 cm, estribo φ6,3: 20φt = 12,6 cm protegidos de cada canto pela 18.2.4; eixo da barra de canto
φ12,5 a d = 2,5 + 0,63 + 0,625 = 3,755 cm da face):
- 30 × 20 com (3, 2): a barra do meio da face de 30 está a 15 − 3,755 = 11,245 cm do canto ≤ 12,6: protegida, o cálculo
  não põe grampo. Pedido à mão («x», 1): um grampo em pé de h − 2c = 20 − 5 = 15 cm.
- 40 × 30 com (4, 3): nas faces de 40 as do meio ficam a (40 − 7,51)/3 = 10,83 cm do canto mais perto ≤ 12,6 e nas de 30
  a do meio a 11,245: todas protegidas, o cálculo não põe grampo. «Todas»: 2 em pé de 30 − 5 = 25 cm e 1 deitado de
  40 − 5 = 35 cm.
"""
from __future__ import annotations

import dataclasses

import pytest

from estructo.pilares import armacao as ar


def _la(b, h, n, arranjo, **kw):
    return ar.LanceArmacao("TERREO", 0.0, 3.0, b, h, n, 12.5, 6.3, 0.15, arranjo=arranjo, **kw)


def test_grampo_a_mao_e_em_todas_as_barras_contra_a_conta():
    la = _la(0.30, 0.20, 6, (3, 2))
    assert ar.grampos_por_camada(la, 0.025) == []
    com = dataclasses.replace(la, grampos_extra=(("x", 1),))
    assert ar.grampos_por_camada(com, 0.025) == pytest.approx([0.15])
    fora = dataclasses.replace(la, grampos_extra=(("y", 1), ("x", 2)))          # sem barra do meio: ignorados
    assert ar.grampos_por_camada(fora, 0.025) == []
    la2 = _la(0.40, 0.30, 10, (4, 3))
    assert ar.grampos_por_camada(la2, 0.025) == []
    assert sorted(ar.grampos_por_camada(dataclasses.replace(la2, grampos_todas=True), 0.025)) == pytest.approx(
        [0.25, 0.25, 0.35])


def test_grampo_pedido_entra_na_armacao_e_na_secao():
    from estructo.aplicacoes import pilar_detalhe as pdt
    la = dataclasses.replace(_la(0.30, 0.20, 6, (3, 2)), grampos_extra=(("x", 1),))
    arm = ar.armar_pilar([la], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.60,
                         aco_estribo="CA-50")
    est = next(p for p in arm.posicoes if p.tipo == "estribo")
    g = next(p for p in arm.posicoes if p.tipo == "grampo")
    # um grampo por camada de estribo: 300 / 15 = 20 camadas no lance (sem estribos na fundação neste caso)
    assert arm.estribos_fundacao == 0 and est.quantidade == 20
    assert g.medidas_cm == (15.0,) and g.quantidade == 20
    doc = pdt.documentos("P1", [la], arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE,
                         aco_estribo="CA-50")[0]
    mapa = doc.aplicacao["barras_secao"]
    assert len(mapa) == 6 and {(v["nx"], v["ny"]) for v in mapa.values()} == {(3, 2)}


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _editor(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto

    from test_fatia_pilar import caso
    proj, ed = caso()
    janela.definir_projeto(proj)
    janela.dimensionar_pilares(mostrar=False)
    janela.confirmar_detalhar = lambda t: True
    janela.detalhar_elementos(("pilares",))
    p = ed.pilares[0]
    doc = next(d for d in ed.documentos if d.tipo == "armadura_pilar" and d.nome.startswith(p.nome))
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    return ed, p, doc, ed_j


def _centro(doc, oid):
    from estructo.desenho import documento as dd
    return dd.geometria(next(o for o in doc.objetos if o.id == oid)).pontos[0]


def test_grampo_manual_dois_de_cada_vez_e_faces_opostas(janela, qtbot):
    ed, p, doc, ed_j = _editor(janela, qtbot)
    assert any(k.endswith(".adicionar_grampo") for k in ed_j.ribbon.botoes)
    mapa = doc.aplicacao["barras_secao"]
    nx, ny = next(iter(mapa.values()))["nx"], next(iter(mapa.values()))["ny"]
    assert (nx, ny) == (3, 2)                     # 6 barras, a seção 50 × 20 deitada
    def barra(i, j):
        return next(k for k, v in mapa.items() if (v["i"], v["j"]) == (i, j))
    cima, baixo = barra(1, ny - 1), barra(1, 0)
    canto_a, canto_b = barra(0, 0), barra(nx - 1, 0)
    ed_j.perguntar_modo_grampo = lambda: "manual"
    assert ed_j.adicionar_grampo()
    v = ed_j.vista
    # mesma face (os dois cantos de baixo): recusa e o comando continua
    v.clicar_ponto(_centro(doc, canto_a))
    v.clicar_ponto(_centro(doc, canto_b))
    v.concluir_ferramenta()
    assert ed_j.grampo_pedido is None and "mesma face" in ed_j.mensagem.text()
    assert v.ferramenta.ids == [canto_a]          # a segunda sai; escolhe-se outra
    # mais de dois: recusa o terceiro
    v.clicar_ponto(_centro(doc, baixo))
    assert v.ferramenta.ids == [canto_a, baixo]
    v.clicar_ponto(_centro(doc, cima))
    assert "só dois ferros" in ed_j.mensagem.text() and v.ferramenta.ids == [canto_a, baixo]
    v.desfazer_ponto()
    v.desfazer_ponto()
    v.clicar_ponto(_centro(doc, cima))
    v.clicar_ponto(_centro(doc, baixo))
    v.concluir_ferramenta()
    lance = mapa[cima]["lance"]
    par = ["y", 1] if mapa[cima]["girada"] else ["x", 1]
    assert ed_j.grampo_pedido == (p.id, lance, {"par": par})
    assert janela.aplicar_grampo(ed, *ed_j.grampo_pedido)
    assert p.grampos_editor == {lance: {"pares": [par]}}


def test_grampo_em_todas_as_barras(janela, qtbot):
    ed, p, doc, ed_j = _editor(janela, qtbot)
    ed_j.perguntar_modo_grampo = lambda: "todas"
    assert ed_j.adicionar_grampo()
    lance = ed_j.grampo_pedido[1]
    assert ed_j.grampo_pedido == (p.id, lance, {"todas": True})
    assert janela.aplicar_grampo(ed, *ed_j.grampo_pedido)
    assert p.grampos_editor == {lance: {"todas": True}}
