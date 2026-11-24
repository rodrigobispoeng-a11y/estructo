"""Pedidos do Eng. Rodrigo de 23/11/2026, 19h17–19h21 (Cuiabá), no editor de armaduras:
- juntar ou mesclar ferros: um ferro só, com UMA descrição centrada nele, com as propriedades novas;
- a tabela de ferros inserida aparece fora da plotagem e se move livremente (grip e F4);
- o texto da faixa de estribos não encosta na linha (o vão de 1,5 mm é até o traço da letra, e a tela põe o texto
  pela linha de base, como o DXF e o PDF);
- caixa de seleção (clicar e arrastar) para escolher vários ferros;
- vários ferros escolhidos: bitola e medida das dobras para todos.
"""
from __future__ import annotations

import copy

import pytest
from PySide6.QtCore import QPointF, Qt

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import forma_ferro as ff
from estructo.desenho.ferramentas_ferro import juntar_no_documento
from estructo.desenho.ferro_desenho import FORMATO_TQS, Ferro, representacao
from estructo.desenho.fonte_romans import tracos_do_texto
from estructo.desenho.relacao_ferros import TabelaFerros
from estructo.modelo.elementos import DesenhoPlanta


def _texto(texto, x, y, conjunto="", nivel=229):
    return dd.ObjetoDesenho(nivel, anotacao=DesenhoPlanta(pontos=[(x, y)], texto=texto, altura_texto=2.0),
                            conjunto=conjunto)


def _doc_tqs():
    """Dois ferros de cima no formato do TQS (pilar/viga), cada um com a chamada solta em palavras, e a vista do N2
    na elevação."""
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(229, "Textos de armação"),
                                      dd.NivelDesenho(222, "Elevação", travado=True)])
    doc.aplicacao = {"tipo": "pilar", "formato": FORMATO_TQS, "objetos": []}
    doc.objetos = [
        dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 1.0), (2.0, 1.0)], bitola=10, quantidade=2, marca=1),
                         id="A", conjunto="N1"),
        _texto("2", 0.8, 0.9, "N1"), _texto("N1", 0.9, 0.9, "N1"), _texto("C=200", 1.0, 0.9, "N1"),
        dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(1.5, 1.0), (4.0, 1.0)], bitola=12.5, quantidade=2, marca=2),
                         id="B", conjunto="N2"),
        _texto("2", 2.6, 0.9, "N2"), _texto("N2", 2.7, 0.9, "N2"), _texto("C=250", 2.8, 0.9, "N2"),
        dd.ObjetoDesenho(222, dd.dt.Primitiva("Polilinha", [(1.5, 5.0), (4.0, 5.0)]), id="ELEV2", conjunto="N2"),
        _texto("OUTRO", 0.5, 3.0),
    ]
    return doc


def test_juntar_deixa_uma_descricao_centrada_com_as_propriedades_novas():
    doc = _doc_tqs()
    cd.aplicar(doc, juntar_no_documento(doc, "A", "B", True))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert textos == ["OUTRO"]                               # as chamadas soltas dos dois saíram
    (f,) = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert (f.bitola, f.quantidade, f.cotas_trechos) == (12.5, 4, True)
    # a chamada nova é a do próprio ferro: uma linha, centrada no trecho reto (0 a 4 m → meio em x = 2)
    rep = representacao(f, doc.escala, FORMATO_TQS)
    (cham,) = [t for t in rep.textos if "N1" in t.texto]
    assert cham.texto == "4 N1 ø 12.5 C=400"
    assert cham.pontos[0][0] == pytest.approx(2.0)
    # a elevação do N2 passa ao conjunto do ferro junto: apagar o ferro leva os dois
    assert next(o for o in doc.objetos if o.id == "ELEV2").conjunto == "N1"
    cd.aplicar(doc, cd.apagar_conjunto(doc, ["A"]))
    assert [o.id for o in doc.objetos if o.anotacao is None] == []


def test_tabela_inserida_aparece_fora_da_plotagem_e_a_gerada_nao(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from tests.test_aplicacao_sapata_desenho import _doc
    doc = _doc()
    geradas = [o.id for o in doc.objetos if o.tabela is not None]
    nova = dd.ObjetoDesenho(geradas and next(o.nivel for o in doc.objetos if o.tabela is not None),
                            tabela=TabelaFerros(tipo="tabela_resumo", origem=(5.0, 5.0)))
    doc.objetos.append(nova)
    vista = VistaDocumento(doc)
    qtbot.addWidget(vista)
    assert nova.id in vista.itens                            # a inserida pelo usuário, na tela
    assert not any(g in vista.itens for g in geradas)       # as do detalhe gerado, só na prancha


def _vista(doc, qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    qtbot.waitExposed(v)
    v._aplicar_escala(100.0)
    v._mover_centro(2.0, 2.0)
    return v


def _doc_livre():
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(9, "Geral")])
    doc.objetos = [
        dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 2.3), (0.0, 2.0), (3.0, 2.0), (3.0, 2.3)], bitola=10, marca=1),
                         id="F1"),
        dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 1.3), (0.0, 1.0), (3.0, 1.0), (3.0, 1.3)], bitola=8, marca=2),
                         id="F2"),
        dd.ObjetoDesenho(9, ferro=Ferro(pontos=[(0.0, 3.0), (3.0, 3.0)], bitola=8, marca=3), id="RETO"),
        dd.ObjetoDesenho(9, tabela=TabelaFerros(tipo="ferros", origem=(5.0, 3.0)), id="TAB"),
    ]
    return doc


def test_f4_move_a_tabela_seguindo_o_mouse(qtbot):
    v = _vista(_doc_livre(), qtbot)
    v.selecionar(["TAB"])
    v._ultimo_ponto = (5.0, 3.0)
    v.setFocus()
    qtbot.keyClick(v, Qt.Key.Key_F4)
    assert v.ferramenta is not None and v.ferramenta.nome == "Mover"
    v.clicar_ponto((6.0, 1.0))                              # o clique larga a seleção
    tab = next(o for o in v.doc.objetos if o.id == "TAB").tabela
    assert tuple(tab.origem) == pytest.approx((6.0, 1.0))


def test_grip_da_tabela_move_a_origem():
    doc = _doc_livre()
    cd.aplicar(doc, cd.mover_vertice(doc, "TAB", 0, (1.0, -2.0)))
    assert tuple(next(o for o in doc.objetos if o.id == "TAB").tabela.origem) == pytest.approx((1.0, -2.0))


def test_caixa_de_selecao_janela_e_cruzamento(qtbot):
    v = _vista(_doc_livre(), qtbot)
    def px(x, y):                                       # inverso de `_modelo_no_pixel`
        c = QPointF(v.canvas.viewport().rect().center())
        cx, cy = v._centro()
        return QPointF(c.x() + (x - cx) * v._escala, c.y() - (y - cy) * v._escala)
    # janela (da esquerda para a direita): os dois ferros com dobras inteiros dentro; o reto (y = 3) fica de fora
    v.clique_esquerdo(px(-0.5, 2.5))
    v.mover_cursor(px(3.6, 0.4))
    v.soltar_esquerdo(px(3.6, 0.4))
    assert set(v.selecionados) == {"F1", "F2"}
    # cruzamento (da direita para a esquerda): a caixa só toca o reto e o F1
    v.clique_esquerdo(px(1.6, 3.2))
    v.soltar_esquerdo(px(1.4, 1.97))
    assert set(v.selecionados) == {"RETO", "F1"}
    # clique no vazio sem arrasto limpa
    v.clique_esquerdo(px(1.5, 1.5))
    v.soltar_esquerdo(px(1.5, 1.5))
    assert v.selecionados == []


def test_varios_ferros_bitola_e_dobras():
    doc = _doc_livre()
    cd.aplicar(doc, cd.editar_ferros(doc, ["F1", "F2", "RETO"], bitola=12.5, dobra_cm=40))
    for ident in ("F1", "F2"):
        f = next(o for o in doc.objetos if o.id == ident).ferro
        ts = ff.trechos(f)
        assert f.bitola == 12.5
        assert (round(ts[0].medida_cm), round(ts[-1].medida_cm)) == (40, 40)
    assert next(o for o in doc.objetos if o.id == "RETO").ferro.bitola == 12.5
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_ferros(doc, ["TAB"], bitola=10)


@pytest.fixture(scope="module")
def doc_viga():
    from test_juntar_ferros import _processado

    from estructo.aplicacoes import viga_desenho as vd
    vp = _processado()
    return vd.documento(vp.dimensionamento, vp.armacao)


def _extremos(o, mm):
    """(y mais baixo, y mais alto) dos traços do texto, m do documento."""
    a = o.anotacao
    polis, _w = tracos_do_texto(a.texto, a.altura_texto * mm)
    ys = [y for pl in polis for _x, y in pl]
    return a.pontos[0][1] + min(ys), a.pontos[0][1] + max(ys)


def test_textos_da_faixa_a_1_5_mm_do_traco(doc_viga):
    mm = doc_viga.escala / 1000.0
    f = next(o for o in doc_viga.objetos if o.ferro is not None and o.ferro.faixa)
    y = f.ferro.faixa[0][1]
    textos = [o for o in doc_viga.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"
              and o.conjunto == "N5" and abs(o.anotacao.pontos[0][1] - y) < 6 * mm]
    assert {o.anotacao.texto for o in textos} >= {"N5", "C/16.5", "30", "ø 5", "(480)"}
    for o in textos:
        lo, hi = _extremos(o, mm)
        vao = lo - y if lo > y else y - hi
        assert vao >= 1.5 * mm - 1e-9, (o.anotacao.texto, vao / mm)


def test_texto_na_tela_pela_linha_de_base(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(9, "Geral")])
    doc.objetos = [dd.ObjetoDesenho(9, anotacao=DesenhoPlanta(pontos=[(1.0, 1.0)], texto="(480)", altura_texto=2.0,
                                                              fonte="Romans"), id="T")]
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    item = v.itens["T"]
    from estructo_ui.desenho2d.texto_romans import TextoCad
    t = item if isinstance(item, TextoCad) else next(c for c in item.childItems() if isinstance(c, TextoCad))
    base = t.mapToScene(QPointF(0.0, t.linha_de_base()))
    assert base.y() == pytest.approx(-1.0, abs=1e-6) or base.y() == pytest.approx(1.0, abs=1e-6)


# --- 19h24–19h26: título editável e escala do detalhe ------------------------------------------------------------
def test_dois_cliques_no_titulo_reescrevem(doc_viga, qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = copy.deepcopy(doc_viga)
    titulo = next(o for o in doc.objetos if cd.e_titulo(doc, o))
    assert titulo.anotacao.texto == "V1"
    x, y = titulo.anotacao.pontos[0]
    h = titulo.anotacao.altura_texto * doc.escala / 1000.0
    assert cd.titulo_no_ponto(doc, (x + 0.3 * h, y + 0.5 * h)) == titulo.id
    assert cd.titulo_no_ponto(doc, (x - 5 * h, y)) == ""
    cd.aplicar(doc, cd.editar_titulo(doc, titulo.id, "V1 = V3"))
    assert next(o for o in doc.objetos if o.id == titulo.id).anotacao.texto == "V1 = V3"
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_titulo(doc, titulo.id, "  ")
    outro = next(o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "20/50")
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_titulo(doc, outro.id, "x")
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    pedidos = []
    v.tituloDuploClique.connect(pedidos.append)
    v._modelo_no_pixel = lambda px, py: (x + 0.3 * h, y + 0.5 * h)      # o duplo clique cai sobre o título
    v.objeto_no_pixel = lambda pos: ""
    assert v.duplo_clique(QPointF(0, 0)) and pedidos == [titulo.id]


def test_escala_do_detalhe_com_desfazer_e_os_textos_acompanham(doc_viga, qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = copy.deepcopy(doc_viga)
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    assert v.escala_vista == 50
    with pytest.raises(cd.ComandoRecusado):
        cd.definir_escala(doc, 0)
    with pytest.raises(cd.ComandoRecusado):
        cd.definir_escala(doc, 62.5)
    assert v.comando_documento(cd.definir_escala, 25)
    assert (doc.escala, v.escala_vista) == (25, 25.0)        # a altura dos textos na tela é mm de papel × 25
    v.desfazer()
    assert (doc.escala, v.escala_vista) == (50, 50.0)


def test_escala_vai_para_a_vista_da_folha():
    """A vista nova da folha nasce na escala do documento (`folha.inserir_vista`)."""
    import inspect

    from estructo.desenho import folha as fo
    assert "int(escala or doc.escala)" in inspect.getsource(fo.inserir_vista)


def test_formas_travadas_capturaveis_ao_desenhar(qtbot):
    """Pedido de 23/11/2026 19h46: a forma num nível travado não se seleciona, mas captura ao desenhar: com a Linha em
    andamento, o ponto perto do meio da face (travada) cai sobre ela (mais próximo) ou no meio dela."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(1, "Desenho"), dd.NivelDesenho(2, "Vigas", travado=True)])
    doc.objetos.append(dd.ObjetoDesenho(2, Primitiva("Linha", [(0.0, 0.0), (10.0, 0.0)]), id="FACE"))
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    v.enquadrar()
    raio = v.raio_snap_px / v._escala
    perto = (3.0, 0.3 * raio)
    assert "FACE" not in {o.id for o in doc.editaveis()}                       # travada: a seleção não pega
    assert v.iniciar_ferramenta("Linha")
    ponto, snap = v.capturar(perto, v.referencias_perto(perto), None)
    assert snap is not None and ponto[1] == pytest.approx(0.0)


def test_escala_reposiciona_os_textos_pelo_vao_no_papel():
    """Pedido de 23/11/2026 19h50: na troca de escala, os textos mantêm o vão em mm de papel até a linha mais próxima.
    Oráculo à mão: linha y = 0; texto «N1» de 2,5 mm com a base a 1 mm de papel acima dela (1:50 → y = 0,05 m).
    Em 1:25 (k = 0,5): y = 0,025 m, que continua 1 mm de papel. O x do início, a 1,0 m, vai a 2 + 0,5·(1 − 2) = 1,5,
    com o ponto da linha mais perto do centro do texto em x = 2,0 (centro do texto a 1,0 + largura/2)."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.modelo.elementos import DesenhoPlanta
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, Primitiva("Linha", [(-5.0, 0.0), (5.0, 0.0)]), id="L")])
    doc.escala = 50
    w = largura_do_texto("N1", 2.5) * 0.05
    x0 = 2.0 - w / 2
    doc.objetos += [
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", texto="N1", pontos=[(x0, 0.05)], altura_texto=2.5),
                         id="T"),
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", texto="LONGE", pontos=[(0.0, 3.0)],
                                                   altura_texto=2.5), id="LONGE")]
    h = cd.HistoricoDocumento(doc)
    h.executar(cd.definir_escala(doc, 25))
    o = {x.id: x for x in doc.objetos}
    assert o["T"].anotacao.pontos[0] == pytest.approx((2.0 - w / 4, 0.025))
    assert o["LONGE"].anotacao.pontos[0] == pytest.approx((0.0, 3.0))      # a 60 mm de papel: fica
    h.desfazer()
    assert {x.id: x for x in doc.objetos}["T"].anotacao.pontos[0] == pytest.approx((x0, 0.05))


def test_linha_auxiliar_traco_longo_traco_curto_na_tela(qtbot):
    """Pedido de 23/11/2026 19h50: as linhas auxiliares dos apoios (nível «(traço longo-traço curto TQS)») saem na
    tela como plotadas: traço de 5 mm, vão de 4, traço de 1, vão de 5 (ESTILO_TQS_0003), em 2 px por mm."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    from estructo_ui.desenho2d.documento_vista import VistaDocumento, padrao_de_linha_na_tela
    assert padrao_de_linha_na_tela("Faces dos apoios (traço longo-traço curto TQS)") == [10.0, 8.0, 2.0, 10.0]
    assert padrao_de_linha_na_tela("Forma") == []
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(234, "Faces dos apoios (traço longo-traço curto TQS)")])
    doc.objetos.append(dd.ObjetoDesenho(234, Primitiva("Linha", [(0.0, 0.0), (0.0, 3.0)]), id="AUX"))
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    assert list(v.itens["AUX"].pen().dashPattern()) == [10.0, 8.0, 2.0, 10.0]
