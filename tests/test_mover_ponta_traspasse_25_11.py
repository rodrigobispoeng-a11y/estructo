"""«Mover ponta» e «Mover ponta com traspasse» (pedido do Eng. Rodrigo, 24/11/2026 22h50 Cuiabá).

«Mover ponta funciona igual arrastar o grip: ele até reconhece o cobrimento das linhas de contorno, mas não estende
criando traspasse; mover ponta com traspasse faz com que o ferro se estenda [...] até aquele ponto e soma o comprimento
de traspasse (calculado de acordo com a bitola, fck e região, boa ou má aderência).»

Oráculo à mão, NBR 6118:2023, φ 10 CA-50, fck 25 MPa, γc 1,4, γs 1,15, α0t = 2,0 (tabela 9.4, todas na mesma seção):
  fct,m = 0,3·25^(2/3) = 2,5650; fctd = 0,7·2,5650/1,4 = 1,2825 MPa (8.2.5, 9.3.2.1)
  boa: fbd = 2,25·1,0·1,0·1,2825 = 2,8856; ℓb = (10/4)·(434,78/2,8856) = 376,7 mm (≥ 25φ); ℓb,nec = 376,7
       ℓ0t = 2,0·376,7 = 753,4 mm ≥ máx(0,3·2·376,7 = 226; 150; 200) → 75,3 cm → 80 cm (de 5 em 5 para cima)
  má:  fbd = 0,7·2,8856 = 2,0199; ℓb = 538,1 mm; ℓ0t = 1076,3 mm → 107,6 cm → 110 cm
Região (9.3.1): viga h = 50 cm (< 60): o negativo, a 50 − 3 = 47 cm da face de baixo, está acima dos 30 cm → má; o
positivo, a 3 cm → boa. A barra do pilar é vertical → boa.
Geometria: negativo (0; 1,0)-(2; 1,0), ponta da direita, ponto de referência (3,0; 1,2) → projeta em x = 3,0 e vai a
3,0 + 1,10 = 4,10, mesmo com uma borda em x = 4,12 (sem encaixe no cobrimento). Positivo (0; −0,5)-(2; −0,5) com
«Mover ponta» até (2,98; −0,5) perto da borda x = 3,0: encaixa no cobrimento padrão 3 cm → 2,97.
"""
from __future__ import annotations

import pytest

from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import mover_ponta as mp
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro


def _doc(tipo="armadura_viga", **aplicacao):
    objs = [dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 1.0), (2.0, 1.0)], marca=1, bitola=10.0), id="NEG"),
            dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, -0.5), (2.0, -0.5)], marca=2, bitola=10.0), id="POS"),
            dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(5.0, 0.0), (5.0, 3.0)], marca=3, bitola=10.0), id="VERT"),
            dd.ObjetoDesenho(221, primitiva=Primitiva("Linha", [(3.0, -1.0), (3.0, 0.0)]), id="BORDA"),
            dd.ObjetoDesenho(221, primitiva=Primitiva("Linha", [(4.12, 0.5), (4.12, 1.5)]), id="BORDA2")]
    doc = dd.DocumentoDesenho(tipo=tipo, nome="V1", escala=50, objetos=objs,
                              niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(221, "Contorno")])
    doc.aplicacao = {"tipo": "viga", "objetos": [o.id for o in objs], **aplicacao} if aplicacao else {}
    return doc


def _f(doc, ident):
    return next(o for o in doc.objetos if o.id == ident).ferro


def test_traspasse_pela_bitola_fck_e_regiao():
    doc = _doc(elevacao_topo=0.50)
    neg = mp.traspasse_do_ferro(doc, _f(doc, "NEG"), fck=25.0)
    pos = mp.traspasse_do_ferro(doc, _f(doc, "POS"), fck=25.0)
    assert (neg.boa_aderencia, neg.comprimento) == (False, pytest.approx(1.10))
    assert (pos.boa_aderencia, pos.comprimento) == (True, pytest.approx(0.80))
    pilar = _doc("armadura_pilar")
    assert mp.traspasse_do_ferro(pilar, _f(pilar, "VERT"), fck=25.0).comprimento == pytest.approx(0.80)
    # detalhe sem a posição da barra: má aderência; sem fck, o menor (20 MPa): o maior traspasse
    solto = _doc("armadura_laje")
    t = mp.traspasse_do_ferro(solto, _f(solto, "POS"))
    assert not t.boa_aderencia and t.fck == 20.0 and t.comprimento > 1.10


def test_mover_ponta_com_traspasse_passa_do_ponto():
    doc = _doc(elevacao_topo=0.50)
    t = fd.nova("Mover ponta com traspasse", fck=25.0)
    assert t.clicar(doc, ["NEG"], (1.95, 1.0)) is None
    dif = t.clicar(doc, ["NEG"], (3.0, 1.2))
    assert t.terminou and t.traspasse.comprimento == pytest.approx(1.10)
    depois = dif.alterados[0].depois.ferro
    assert [tuple(p) for p in depois.pontos] == [pytest.approx((0.0, 1.0)), pytest.approx((4.10, 1.0))]


def test_mover_ponta_como_o_grip_encaixa_no_cobrimento():
    doc = _doc(elevacao_topo=0.50)
    t = fd.nova("Mover ponta")
    t.clicar(doc, ["POS"], (1.9, -0.5))
    dif = t.clicar(doc, ["POS"], (2.98, -0.5))
    assert tuple(dif.alterados[0].depois.ferro.pontos[1]) == pytest.approx((2.97, -0.5))
    # a ponta da esquerda, clicada perto dela, anda sem traspasse
    t = fd.nova("Mover ponta")
    t.clicar(doc, ["POS"], (0.1, -0.5))
    dif = t.clicar(doc, ["POS"], (-0.5, -0.4))
    assert [tuple(p) for p in dif.alterados[0].depois.ferro.pontos] == [pytest.approx((-0.5, -0.5)),
                                                                        pytest.approx((2.0, -0.5))]


def test_botoes_no_editor_e_ordem_livre(qtbot):
    from PySide6.QtCore import QPointF

    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    j = JanelaDocumentoProjeto(_doc("armadura_viga", elevacao_topo=0.50), None)
    qtbot.addWidget(j)
    j.resize(900, 700)
    j.show()
    j.vista.enquadrar()
    assert "editor.mover_ponta" in j.ribbon.botoes and "editor.mover_ponta_traspasse" in j.ribbon.botoes
    assert j.usar("Mover ponta com traspasse") and j.vista._escolha is not None     # pede o ferro
    j.vista.clique_esquerdo(QPointF(j.vista.canvas.mapFromScene(QPointF(1.0, 1.0))))
    assert j.vista.selecionados == ["NEG"] and j.vista._escolha is None
    j.vista.clicar_ponto((1.95, 1.0))
    j.vista.clicar_ponto((3.0, 1.0))
    # sem edifício: o menor fck (20 MPa) e má aderência → ℓ0t maior que os 110 cm de fck 25
    assert _f(j.vista.doc, "NEG").pontos[1][0] > 4.10 and "traspasse" in j.mensagem.text()


# «Mover» ferro do TQS V26 (VIFM, 28/11/2026): «Selec. o ferro (extrem.)», «Valor a mover (cm) ou ponto». À mão: o NEG
# (0; 1,0)-(2; 1,0) clicado na ponta da direita e 30 cm → (0,3; 1,0)-(2,3; 1,0); −50 pela ponta da esquerda (para
# dentro dela, a barra vai para a direita) → (0,5; 1,0)-(2,5; 1,0); pelo ponto (3,0; 1,4) com a ponta da direita: a
# projeção no alinhamento é x = 3,0 e o ferro anda 1,0 → (1,0; 1,0)-(3,0; 1,0). O comprimento não muda (2,0 m), e a
# borda em x = 3,0 não encaixa nada (o ferro inteiro anda, sem cobrimento).

def _pontos(dif):
    return [tuple(p) for p in dif.alterados[0].depois.ferro.pontos]


def test_mover_ferro_por_valor_e_por_ponto():
    doc = _doc(elevacao_topo=0.50)
    t = fd.nova("Mover ferro")
    assert t.clicar(doc, ["NEG"], (1.95, 1.0)) is None and t.pedido == "Valor a mover (cm) ou ponto"
    assert _pontos(t.valor(doc, ["NEG"], 30.0)) == [pytest.approx((0.3, 1.0)), pytest.approx((2.3, 1.0))]
    assert t.terminou
    t = fd.nova("Mover ferro")
    t.clicar(doc, ["NEG"], (0.05, 1.0))
    assert _pontos(t.valor(doc, ["NEG"], -50.0)) == [pytest.approx((0.5, 1.0)), pytest.approx((2.5, 1.0))]
    t = fd.nova("Mover ferro")
    t.clicar(doc, ["NEG"], (1.95, 1.0))
    assert _pontos(t.clicar(doc, ["NEG"], (3.0, 1.4))) == [pytest.approx((1.0, 1.0)), pytest.approx((3.0, 1.0))]
    # o vertical: o ponto de cima, +20 → sobe 20 cm
    t = fd.nova("Mover ferro")
    t.clicar(doc, ["VERT"], (5.0, 2.9))
    assert _pontos(t.valor(doc, ["VERT"], 20.0)) == [pytest.approx((5.0, 0.2)), pytest.approx((5.0, 3.2))]


def test_botao_mover_ferro_no_editor(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    j = JanelaDocumentoProjeto(_doc("armadura_viga", elevacao_topo=0.50), None)
    qtbot.addWidget(j)
    assert "editor.mover_ferro" in j.ribbon.botoes
    j.vista.selecionar(["POS"])
    assert j.usar("Mover ferro")
    j.vista.clicar_ponto((1.9, -0.5))
    j.vista._passo(lambda f: f.valor(j.vista.doc, j.vista.selecionados, 15.0))
    assert [tuple(p) for p in _f(j.vista.doc, "POS").pontos] == [pytest.approx((0.15, -0.5)),
                                                                 pytest.approx((2.15, -0.5))]
