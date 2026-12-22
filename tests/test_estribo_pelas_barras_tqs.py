"""«Inserir estribo fechado» escolhendo as barras na seção, como no TQS V26 (levantamento de 28/11/2026, P1 do
Mod-Padrão, capturas 07 e 08 do editor de pilares): o estribo novo envolve as barras escolhidas e vira uma posição
própria, na mesma camada do estribo do lance.

Oráculo à mão (P1 20 × 50, 6 ø 10 em (3, 2), estribo ø 5, c = 2,5 cm; eixo das barras a d = 2,5 + 0,5 + 0,5 = 3,5 cm
da face): x das barras 3,5; 25; 46,5. Estribo envolvendo as barras do meio e da direita (i = 1..2, j = 0..1):
largura externa = 46,5 − 25 + 1,0 (ø 10) + 2 × 0,5 (ø 5) = 23,5 cm e altura = 20 − 2 × 2,5 = 15 cm (o TQS dá 24 × 15,
C = 93, para o principal 45 × 15 com C = 135; aqui o principal sai com C = 137 e o novo com o mesmo tipo de estribo:
`_comprimento_estribo_cm(0,235; 0,15)` = 94). Quantidade: a do estribo principal (uma por camada)."""
from __future__ import annotations

import dataclasses

import pytest

from estructo.pilares import armacao as ar

# D-2433: escritos com o N de cada seção (o Nd da base no lance inteiro tem o próprio teste)
pytestmark = pytest.mark.usefixtures("pilares_n_topo_antes_d2433")


def _la(**kw):
    return ar.LanceArmacao("TERREO", 0.0, 3.0, 0.50, 0.20, 6, 10.0, 5.0, 0.12, arranjo=(3, 2), **kw)


def test_medidas_do_estribo_interno_contra_a_conta():
    w, z = ar.medidas_estribo_extra(_la(), 0.025, ("fechado", 1, 0, 2, 1))
    assert (w, z) == pytest.approx((0.235, 0.15))
    w, z = ar.medidas_estribo_extra(_la(), 0.025, ("fechado", 0, 0, 2, 1))       # todas: o próprio principal
    assert (w, z) == pytest.approx((0.45, 0.15))
    with pytest.raises(ValueError):
        ar.medidas_estribo_extra(_la(), 0.025, ("fechado", 2, 0, 3, 1))           # fora do arranjo


def test_estribo_interno_vira_posicao_na_mesma_camada():
    la = _la(estribos_extra=(("fechado", 1, 0, 2, 1),))
    arm = ar.armar_pilar([la], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.60)
    est = [p for p in arm.posicoes if p.tipo == "estribo"]
    assert [p.medidas_cm for p in est] == [(45.0, 15.0), (23.5, 15.0)]
    assert est[1].comprimento_cm == ar._comprimento_estribo_cm(0.235, 0.15, 5.0, "60A") == 94
    assert est[1].quantidade == est[0].quantidade
    dois = dataclasses.replace(la, estribos_extra=(("fechado", 0, 0, 1, 1), ("fechado", 1, 0, 2, 1)))
    arm2 = ar.armar_pilar([dois], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.60)
    est2 = [p for p in arm2.posicoes if p.tipo == "estribo"]
    assert len(est2) == 2 and est2[1].quantidade == 2 * est2[0].quantidade        # iguais somam: «2x»


def test_estribo_interno_na_secao_e_no_croqui():
    """O documento do lance: o estribo interno N? aparece na seção (do conjunto dele) e no croqui embaixo do principal,
    com a chamada «q N ø C/12 C=94» e a medida 24 (23,5 arredondado) em cima."""
    from estructo.aplicacoes import pilar_detalhe as pdt
    la = _la(estribos_extra=(("fechado", 1, 0, 2, 1),))
    arm = ar.armar_pilar([la], fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.60)
    p_i = [p for p in arm.posicoes if p.tipo == "estribo"][1]
    doc = pdt.documentos("P1", [la], arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE)[0]
    croquis = [o for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo"
               and o.ferro.marca == p_i.numero]
    assert len(croquis) == 1 and croquis[0].ferro.comprimento_cm == 94
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]
    assert f"N{p_i.numero}" in textos and "C=94" in textos and "24" in textos
    na_secao = [o for o in doc.objetos if o.primitiva is not None and f"N{p_i.numero}" in (o.conjunto or "")]
    assert len(na_secao) >= 6                    # os 4 lados, o arco e os 2 ganchos do estribo na seção


def test_ferramenta_no_ritual_do_tqs():
    """Clique em barra, W com dois cantos, R para remover, P retoma a escolha anterior; Enter entrega as barras."""
    from estructo.desenho import documento as dd
    from estructo.desenho import ferramentas_documento as fd
    from estructo.desenho import ferramentas_ferro  # noqa: F401  (registra as ferramentas de ferro)
    from estructo.desenho.detalhes_tipicos import Primitiva
    objs, mapa = [], {}
    for k, (x, y) in enumerate([(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (0.0, 1.0), (1.0, 1.0), (2.0, 1.0)]):
        o = dd.ObjetoDesenho(220, primitiva=Primitiva("Círculo", [(x, y)], raio=0.05), id=f"B{k}")
        objs.append(o)
        mapa[o.id] = {"lance": "L1", "i": k % 3, "j": k // 3, "nx": 3, "ny": 2, "girada": False}
    doc = dd.DocumentoDesenho(objetos=objs, niveis=[dd.NivelDesenho(220, "Armaduras")])
    doc.escala = 50
    doc.aplicacao = {"barras_secao": mapa}
    entregues = []
    t = fd.FERRAMENTAS["Estribo pelas barras"](ao_concluir=lambda ids, tipo: entregues.append((ids, tipo)) or True)
    assert t.pedido.startswith("Selecione os ferros longitudinais na seção")
    t.clicar(doc, [], (1.0, 0.0))
    assert t.opcao("w") and t.pedido == "Primeiro canto"
    t.clicar(doc, [], (1.5, -0.5))
    t.clicar(doc, [], (2.5, 1.5))
    assert t.ids == ["B1", "B2", "B5"]
    assert t.opcao("R")
    t.clicar(doc, [], (2.0, 0.0))
    assert t.ids == ["B1", "B5"] and t.pedido.startswith("Remova")
    assert t.opcao("A")
    t.clicar(doc, [], (1.0, 1.0))
    assert len(t.destacados(doc)) == 3
    t.concluir(doc)
    assert entregues == [(["B1", "B5", "B4"], "fechado")] and t.terminou
    t2 = fd.FERRAMENTAS["Estribo pelas barras"](ao_concluir=lambda ids, tipo: "recusa")
    assert t2.opcao("P") and t2.ids == ["B1", "B5", "B4"]
    with pytest.raises(Exception):
        t2.concluir(doc)
    assert not t2.terminou


def test_editor_do_pilar_estribo_pelas_barras(qtbot):
    """No editor do P1 (50 × 20, (3, 2)): o botão, as 4 barras do meio e da direita, Enter: o pedido vai ao pilar e o
    detalhe refeito tem o estribo novo (posição a mais com as medidas 23,5 × 15 do oráculo); duas barras numa linha
    viram o grampo."""
    from test_grampo_editor_pilar import _centro, _editor
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    ed, p, doc, ed_j = _editor(janela, qtbot)
    assert any(k.endswith(".estribo_pelas_barras") for k in ed_j.ribbon.botoes)
    mapa = doc.aplicacao["barras_secao"]

    def barra(i, j):
        return next(k for k, v in mapa.items() if (v["i"], v["j"]) == (i, j))
    assert ed_j.inserir_estribo_pelas_barras()
    v = ed_j.vista
    assert v.ferramenta.nome == "Estribo pelas barras"
    for i, j in ((1, 0), (2, 0), (1, 1), (2, 1)):
        v.clicar_ponto(_centro(doc, barra(i, j)))
    v.concluir_ferramenta()
    pil, lance, pedido = ed_j.grampo_pedido
    a = mapa[barra(1, 0)]
    esperado = ["fechado", 0, 1, 1, 2] if a["girada"] else ["fechado", 1, 0, 2, 1]
    assert (pil, pedido) == (p.id, {"estribo": esperado})
    assert janela.aplicar_grampo(ed, *ed_j.grampo_pedido)
    assert p.grampos_editor[lance]["estribos"] == [esperado]
    novo = next(d for d in ed.documentos if d.id == doc.id)
    medidas = sorted(o.ferro.comprimento_cm for o in novo.objetos if o.ferro is not None
                     and o.ferro.tipo == "estribo")
    assert len(medidas) == 2
