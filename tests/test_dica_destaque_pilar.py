"""Dica do ferro e destaque cruzado seção ↔ detalhe no editor de pilares, como a edição rápida do TQS V26
(levantamento de 28/11/2026, editor-pilares-tqs-v26/NOTAS.md): o mouse na barra mostra «N1 1 ø 10» («P1 1 ø 10» no
TQS; aqui a posição é a do escritório), «Estribo N3 30 ø 5» nos estribos; o ferro escolhido acende também onde mais
aparece (a barra da seção e a da elevação têm a mesma marca)."""
from __future__ import annotations

import pytest

from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_ferro as ff
from estructo.desenho.ferro_desenho import Ferro

from test_fatia_pilar import caso


def test_dica_e_mesma_marca_sem_tela():
    longa = Ferro(pontos=[(0.0, 0.0), (0.0, 3.0)], marca=1, bitola=10.0, quantidade=1)
    estribo = Ferro(pontos=[(0, 0), (0.3, 0), (0.3, 0.3), (0, 0.3), (0, 0)], marca=3, bitola=5.0, tipo="estribo",
                    faixa=[(1.0, 0.0), (1.0, 2.9), 0.10, 30])
    assert ff.dica_do_ferro(longa) == "N1 1 ø 10"
    assert ff.dica_do_ferro(estribo) == "Estribo N3 30 ø 5"
    objs = [dd.ObjetoDesenho(1, ferro=longa, id="ELEV"),
            dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(2.0, 0.0), (2.0, 0.0001)], marca=1, bitola=10.0), id="SEC"),
            dd.ObjetoDesenho(1, ferro=estribo, id="EST"),
            dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(3, 0), (3.3, 0), (3.3, 0.3)], marca=3, bitola=5.0, tipo="estribo"),
                             id="EST_SEC")]
    from estructo.modelo.elementos import DesenhoPlanta
    objs.append(dd.ObjetoDesenho(2, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.2, 1.0)], texto="N3 C/10"), id="TX"))
    doc = dd.DocumentoDesenho(tipo="armadura_pilar", nome="P1", escala=50, objetos=objs,
                              niveis=[dd.NivelDesenho(1, "Ferros"), dd.NivelDesenho(2, "Textos")])
    assert ff.mesma_marca(doc, ["ELEV"]) == ["SEC"]
    assert ff.mesma_marca(doc, ["TX"]) == ["EST", "EST_SEC"]          # o texto do estribo acende os dois
    # as linhas e os círculos do conjunto da marca (a barra na seção, os estribos na elevação) também acendem
    from estructo.desenho.detalhes_tipicos import Primitiva
    doc.objetos.append(dd.ObjetoDesenho(1, primitiva=Primitiva("Círculo", [(5.0, 0.0)], raio=0.005), id="CIRC",
                                        conjunto="N1"))
    doc.objetos.append(dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(6, 0), (6, 1)]), id="SOLTA"))
    assert ff.mesma_marca(doc, ["ELEV"]) == ["SEC", "CIRC"]
    assert ff.mesma_marca(doc, []) == []


def test_editor_de_pilar_dica_e_destaque(qtbot):
    from PySide6.QtCore import QPointF

    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    proj, ed = caso()
    j.definir_projeto(proj)
    assert j.dimensionar_pilares(mostrar=False) is not None
    j.confirmar_detalhar = lambda texto: True
    j.detalhar_elementos(("pilares",))
    p = ed.pilares[0]
    doc = next(d for d in ed.documentos if d.tipo == "armadura_pilar" and d.nome.startswith(p.nome))
    ed_j = JanelaDocumentoProjeto(doc, j, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    ed_j.resize(1200, 900)
    ed_j.show()
    v = ed_j.vista
    v.enquadrar()
    from estructo.desenho import comandos_documento as cd
    # o N1 (longitudinal): a barra da elevação acende as barras da seção (círculos do conjunto N1)
    alvo = next(o for o in v.doc.objetos if o.ferro is not None and o.ferro.marca == 1)
    v.selecionar([alvo.id])
    circulos = {o.id for o in v.doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"
                and "N1" in cd.chaves_do_conjunto(o)}
    assert circulos and circulos <= set(v.cruzados) and v.marcas_cruzadas
    v.selecionar([])
    assert v.cruzados == [] and v.marcas_cruzadas == []
    # o mouse sobre um ponto do ferro: a dica
    x, y = (float(c) for c in alvo.ferro.pontos[0])
    v.mover_cursor(QPointF(v.canvas.mapFromScene(QPointF(x, y))))
    sob = v.objeto_no_pixel(QPointF(v.canvas.mapFromScene(QPointF(x, y))))
    o = next(o for o in v.doc.objetos if o.id == sob)
    if o.ferro is not None:
        assert v.dica == ff.dica_do_ferro(o.ferro) and v.canvas.toolTip() == v.dica
        assert v.dica.startswith(("N", "Estribo N"))


def test_grip_do_texto_do_ferro_move_a_chamada_inteira(qtbot):
    """Grips «no meio e no texto» do TQS V26 (editor de vigas, levantamento de 28/11/2026): o meio do corpo já existia;
    o texto do ferro (a chamada «2 N1 ø 16», várias palavras) escolhido inteiro ganha um grip na primeira palavra, e
    arrastá-lo leva o bloco todo, sem mudar o ferro. À mão: grip em (0,10; 0,05) até (0,40; 0,25) → Δ = (0,30; 0,20)."""
    from PySide6.QtCore import QPointF

    from estructo.modelo.elementos import DesenhoPlanta
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    f = Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1, bitola=16.0, quantidade=2)
    palavras = [("2", 0.10), ("N1", 0.16), ("ø", 0.25), ("16", 0.31)]
    objs = [dd.ObjetoDesenho(1, ferro=f, id="F")] + [
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x, 0.05)], texto=t, altura_texto=2.0),
                         id=f"T{k}") for k, (t, x) in enumerate(palavras)]
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, objetos=objs,
                              niveis=[dd.NivelDesenho(1, "Ferros")])
    j = JanelaDocumentoProjeto(doc, None)
    qtbot.addWidget(j)
    j.resize(900, 700)
    j.show()
    v = j.vista
    v.enquadrar()
    v.selecionar(["T1"])
    assert set(v.selecionados) == {"T0", "T1", "T2", "T3"}
    assert v.vertices_do_grip() == (v.BLOCO_DE_TEXTO, [(0.10, 0.05)]) and len(v.grips_vertice) == 1
    px = lambda x, y: QPointF(v.canvas.mapFromScene(QPointF(x, y)))         # noqa: E731
    v.clique_esquerdo(px(0.10, 0.05))
    v.soltar_esquerdo(px(0.40, 0.25))
    pts = {o.id: tuple(o.anotacao.pontos[0]) for o in v.doc.objetos if o.anotacao is not None}
    for k, (_t, x) in enumerate(palavras):
        assert pts[f"T{k}"] == (pytest.approx(x + 0.30, abs=0.01), pytest.approx(0.25, abs=0.01))
    assert [tuple(p) for p in next(o for o in v.doc.objetos if o.id == "F").ferro.pontos] == [(0.0, 0.0), (2.0, 0.0)]
