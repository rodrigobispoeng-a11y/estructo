"""P.1d3: vista do documento de desenho sobre o núcleo 2D. Oráculos à mão em cada teste."""
import math

import pytest
from PySide6.QtCore import QPointF, Qt

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.modelo.elementos import DesenhoPlanta
from estructo_ui.desenho2d import documento_vista as dv

R = math.radians


def _doc():
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(9, "Geral"), dd.NivelDesenho(1, "Escondido", visivel=False),
                                      dd.NivelDesenho(2, "Travado", travado=True)])
    doc.objetos = [
        dd.ObjetoDesenho(9, Primitiva("Polilinha", [(0.0, 0.0), (2.0, 0.0), (2.0, 1.0)]), id="P"),
        dd.ObjetoDesenho(9, Primitiva("Círculo", [(4.0, 0.5)], raio=0.5), id="C"),
        dd.ObjetoDesenho(9, Primitiva("Arco", [(0.0, 3.0)], raio=1.0, inicio=0.0, varredura=R(90)), id="A"),
        dd.ObjetoDesenho(9, anotacao=DesenhoPlanta(pontos=[(1.0, 2.0)], texto="N1"), id="T"),
        dd.ObjetoDesenho(1, Primitiva("Linha", [(0.0, -2.0), (1.0, -2.0)]), id="ESC"),
        dd.ObjetoDesenho(2, Primitiva("Linha", [(3.0, -2.0), (4.0, -2.0)]), id="TRV"),
    ]
    return doc


@pytest.fixture
def vista(qtbot):
    v = dv.VistaDocumento(_doc())
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    qtbot.waitExposed(v)
    v._aplicar_escala(100.0)              # 100 px por metro
    v._mover_centro(2.0, 1.0)
    return v


def _pixel(v, x, y) -> QPointF:
    return QPointF(v.canvas.mapFromScene(QPointF(x, y)))


def test_desenha_so_os_niveis_visiveis_e_o_travado_nao_seleciona(vista):
    assert set(vista.itens) == {"P", "C", "A", "T", "TRV"}           # ESC está num nível escondido
    assert vista.itens["TRV"].data(0) is None and vista.itens["P"].data(0) == "P"
    assert vista.itens["TRV"].pen().color().name().upper() == dv.COR_TRAVADO.upper()
    vista.selecionar(["TRV", "C"])
    assert vista.selecionados == ["C"]


def test_caminho_do_arco_e_do_circulo():
    # arco de raio 1 em volta da origem, de 0° a 90°: de (1, 0) a (0, 1), caixa de (0, 0) a (1, 1)
    r = dv.caminho_da_primitiva(Primitiva("Arco", [(0.0, 0.0)], raio=1.0, inicio=0.0, varredura=R(90))).boundingRect()
    assert (r.left(), r.top(), r.right(), r.bottom()) == pytest.approx((0.0, 0.0, 1.0, 1.0), abs=1e-6)
    c = dv.caminho_da_primitiva(Primitiva("Círculo", [(4.0, 0.5)], raio=0.5)).boundingRect()
    assert (c.left(), c.top(), c.width()) == pytest.approx((3.5, 0.0, 1.0))


def test_referencias_do_documento():
    refs = dv.referencias_do_documento(_doc())
    # pontas da polilinha e do arco (1, 3) e (0, 4); nada do nível escondido
    assert set(refs.pontos) >= {(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 3.0)}
    assert any(math.isclose(x, 0.0, abs_tol=1e-12) and math.isclose(y, 4.0) for x, y in refs.pontos)
    assert (0.0, -2.0) not in refs.pontos
    assert ((0.0, 0.0), (2.0, 0.0)) in refs.segmentos
    assert ((4.0, 0.5), 0.5, 0.0, 2 * math.pi) in refs.circulos
    assert (1.0, 2.0) in refs.insercoes


def test_clique_seleciona_e_shift_soma(vista, qtbot):
    qtbot.mouseClick(vista.canvas.viewport(), Qt.MouseButton.LeftButton, pos=_pixel(vista, 1.0, 0.0).toPoint())
    assert vista.selecionados == ["P"]
    assert len(vista.grips_vertice) == 3                       # um por vértice da polilinha
    qtbot.mouseClick(vista.canvas.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier,
                     _pixel(vista, 4.5, 0.5).toPoint())        # (4,5; 0,5) fica no traço do círculo
    assert vista.selecionados == ["P", "C"] and vista.grips_vertice == []
    qtbot.mouseClick(vista.canvas.viewport(), Qt.MouseButton.LeftButton, pos=_pixel(vista, 3.0, 2.5).toPoint())
    assert vista.selecionados == []


def test_grip_de_vertice_vai_ao_centro_do_circulo_com_snap_e_desfaz(vista, qtbot):
    vista.selecionar(["P"])
    alvo = _pixel(vista, 4.0, 0.5) + QPointF(3, 3)            # 3 px do centro do círculo: o snap Centro pega
    qtbot.mousePress(vista.canvas.viewport(), Qt.MouseButton.LeftButton, pos=_pixel(vista, 2.0, 1.0).toPoint())
    qtbot.mouseRelease(vista.canvas.viewport(), Qt.MouseButton.LeftButton, pos=alvo.toPoint())
    p = next(o for o in vista.doc.objetos if o.id == "P").primitiva
    assert p.pontos[2] == pytest.approx((4.0, 0.5))
    vista.desfazer()
    assert next(o for o in vista.doc.objetos if o.id == "P").primitiva.pontos[2] == (2.0, 1.0)


def test_comando_desfazer_refazer_e_aviso(vista, qtbot):
    mudancas = []
    vista.documentoMudou.connect(lambda: mudancas.append(1))
    vista.selecionar(["C"])
    assert vista.comando(cd.mover, 1.0, 0.0)
    assert next(o for o in vista.doc.objetos if o.id == "C").primitiva.pontos[0] == (5.0, 0.5)
    vista.setFocus()
    qtbot.keyClick(vista, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert next(o for o in vista.doc.objetos if o.id == "C").primitiva.pontos[0] == (4.0, 0.5)
    qtbot.keyClick(vista, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert next(o for o in vista.doc.objetos if o.id == "C").primitiva.pontos[0] == (5.0, 0.5)
    assert len(mudancas) == 3
    avisos = []
    vista.comandoRecusado.connect(avisos.append)
    assert not vista.comando(cd.escalar, (0, 0), 0)
    assert avisos and "fator" in avisos[0]


def test_copia_fica_selecionada_e_delete_apaga(vista, qtbot):
    vista.selecionar(["C"])
    vista.comando(cd.copiar, 0.0, 2.0)
    nova = vista.selecionados[0]
    assert nova != "C" and nova in vista.itens
    vista.setFocus()
    qtbot.keyClick(vista, Qt.Key.Key_Delete)
    assert nova not in {o.id for o in vista.doc.objetos} and vista.selecionados == []
    vista.desfazer()
    assert nova in {o.id for o in vista.doc.objetos}


def test_enquadrar_mostra_o_documento(vista):
    vista.enquadrar()
    # caixa dos níveis visíveis (o travado entra, o escondido não): x de 0 (polilinha) a 4,5 (círculo), y de −2 (linha
    # travada) a 4 (ponta do arco em (0, 4)); o centro (2,25; 1) fica no meio da tela
    meio = vista.canvas.viewport().rect().center()
    assert _pixel(vista, 2.25, 1.0).x() == pytest.approx(meio.x(), abs=1.5)
    assert _pixel(vista, 2.25, 1.0).y() == pytest.approx(meio.y(), abs=1.5)


def test_clique_no_grip_sem_arrastar_nao_muda_nada(vista, qtbot):
    # 4 px à direita do vértice (2, 1), sem snap ligado: soltar no mesmo pixel não pode levar o vértice para lá
    vista.snaps_ligados = set()
    vista.selecionar(["P"])
    perto = (_pixel(vista, 2.0, 1.0) + QPointF(4, 0)).toPoint()
    qtbot.mousePress(vista.canvas.viewport(), Qt.MouseButton.LeftButton, pos=perto)
    qtbot.mouseRelease(vista.canvas.viewport(), Qt.MouseButton.LeftButton, pos=perto)
    assert next(o for o in vista.doc.objetos if o.id == "P").primitiva.pontos[2] == (2.0, 1.0)
    assert not vista.historico.pode_desfazer


def test_shift_alterna_e_apagar_avisa_a_selecao_nova(vista):
    vista.selecionar(["P", "C"])
    vista.selecionar(["C"], somar=True)
    assert vista.selecionados == ["P"]
    avisos = []
    vista.selecaoMudou.connect(avisos.append)
    vista.comando(cd.apagar)
    assert vista.selecionados == [] and avisos[-1] == []


def test_anotacoes_com_o_desenho_do_nucleo_e_clique_no_texto(qtbot):
    # cota linear horizontal de (0, 0) a (1, 0): mede 1 m = "100" (cm, estilo padrão), sem cadeado no documento solto
    doc = dd.DocumentoDesenho(escala=50, objetos=[
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Cota linear", pontos=[(0.0, 0.0), (1.0, 0.0), (0.5, 0.3)],
                                                   orientacao="horizontal"), id="K"),
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(pontos=[(2.0, 0.0)], texto="N1"), id="T")])
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    qtbot.waitExposed(v)
    filhos = {c.data(5): c for c in v.itens["K"].childItems()}
    assert filhos["texto_cota"].text() == "100" and "cadeado" not in filhos
    texto = v.itens["T"].childItems()[0]
    assert texto.text() == "N1"
    centro = texto.mapToScene(texto.boundingRect().center())
    v.clique_esquerdo(QPointF(v.canvas.mapFromScene(centro)))
    assert v.selecionados == ["T"]


def test_pena_do_nivel_na_tela_e_nas_formas(qtbot):
    # nível 1 «Fôrma»: na tela, a cor das referências do escritório (16/11/2026, `cores_tela`: linha do gabarito
    # branca no fundo preto) em 1 px cosmético; nas fôrmas (Ctrl+P), a pena impressa do nível no esquema padrão
    # (0,50 mm) na escala 1:50 → 0,50 × 50 / 1000 = 0,025 m do modelo, fundo branco
    doc = dd.DocumentoDesenho(escala=50, niveis=[dd.NivelDesenho(1, "Fôrma")], objetos=[
        dd.ObjetoDesenho(1, Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)]), id="L")])
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)
    v.show()
    qtbot.waitExposed(v)
    caneta = v.itens["L"].pen()
    assert caneta.color().name().upper() == "#FFFFFF" and caneta.isCosmetic() and caneta.widthF() == 1.0
    assert v.fundo_pintado().name() == "#000000"
    v.selecionar(["L"])
    avisos = []
    v.selecaoMudou.connect(avisos.append)
    v.setFocus()
    qtbot.keyClick(v, Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier)
    assert v.modo_plotagem and v.selecionados == [] and v.fundo_pintado().name().upper() == "#FFFFFF"
    assert avisos == [[]]                                    # o painel de propriedades fica sabendo
    caneta = v.itens["L"].pen()
    assert not caneta.isCosmetic() and caneta.widthF() == pytest.approx(0.025)
    assert caneta.color().name() == "#000000"
    v.clique_esquerdo(QPointF(v.canvas.mapFromScene(QPointF(0.5, 0.0))))
    assert v.selecionados == []                              # fôrmas sem seleção nem edição
    qtbot.keyClick(v, Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier)
    assert not v.modo_plotagem and v.itens["L"].pen().isCosmetic()


def test_edicao_refaz_so_os_itens_tocados(vista):
    """P.1e3: mover, desfazer e trocar a seleção recriam só os itens dos objetos envolvidos; o índice acompanha."""
    vista.selecionar(["P"])
    outros = {k: vista.itens[k] for k in ("C", "A", "T")}
    antigo_p = vista.itens["P"]
    vista.comando(cd.mover, 10.0, 0.0)
    assert all(vista.itens[k] is item for k, item in outros.items())
    assert vista.itens["P"] is not antigo_p
    assert "P" in vista.indice.consultar((11.9, -0.1, 12.1, 0.1)) and "P" not in vista.indice.consultar((1.9, -0.1, 2.1, 0.1))
    vista.desfazer()
    assert all(vista.itens[k] is item for k, item in outros.items())
    assert "P" in vista.indice.consultar((1.9, -0.1, 2.1, 0.1))
    item_c = vista.itens["C"]
    vista.selecionar(["A"])                                  # P sai, A entra: C fica como estava
    assert vista.itens["C"] is item_c
    assert len(vista.indice) == len(vista.itens) == 5        # os visíveis, o travado inclusive (o escondido não)


def test_snap_ve_o_objeto_movido_depois_da_edicao(vista):
    """As referências se refazem sob demanda depois de cada edição: o snap acha a ponta nova, não a antiga."""
    vista.selecionar(["P"])
    vista.comando(cd.mover, 0.0, -1.0)                       # a ponta (2, 1) vai para (2, 0)
    p = vista.ponto_do_cursor(_pixel(vista, 2.02, 0.02))
    assert p[0] == pytest.approx((2.0, 0.0)) and p[1].tipo == "Extremidade"


def test_centro_de_arco_curto_entra_no_snap_perto_do_cursor(qtbot):
    """Revisão da P.1e3: arco de raio 1 em (0, 0), de 30° a 60°; os pontos do arco ficam longe do centro, mas o snap
    perto do cursor tem de dar o mesmo das referências do documento inteiro: o Centro (0, 0)."""
    from estructo.geometria import snaps as sn
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, Primitiva("Arco", [(0.0, 0.0)], raio=1.0, inicio=R(30),
                                                                     varredura=R(30)), id="A")])
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v._aplicar_escala(100.0)
    v._mover_centro(0.0, 0.0)
    p = v.ponto_do_cursor(_pixel(v, 0.03, 0.02))
    completo = sn.resolver((0.03, 0.02), dv.referencias_do_documento(doc), v.raio_snap_px / v._escala,
                           ativos=v.snaps_ligados)
    assert completo == sn.Snap("Centro", (0.0, 0.0))
    assert p[1] == completo


def _ordem_na_tela(v):
    return [k for k, _z in sorted(((k, it.zValue()) for k, it in v.itens.items()), key=lambda c: c[1])]


def test_ordem_de_desenho_segue_o_documento_depois_de_apagar_desfazer_e_copiar(vista):
    """Revisão da P.1e3: a edição incremental mantém a ordem de desenho (z) igual à ordem do documento."""
    def esperado():
        return [o.id for o in vista.doc.visiveis() if o.id not in vista.selecionados]
    vista.selecionar(["C"])
    vista.comando(cd.apagar)
    vista.selecionar(["A"])                                   # A é redesenhado depois do apagamento
    vista.selecionar([])
    vista.desfazer()                                          # C volta no meio da lista
    assert _ordem_na_tela(vista) == [o.id for o in vista.doc.visiveis()]
    vista.selecionar(["P"])
    vista.comando(cd.copiar, 0.0, 5.0)                        # a cópia vai para o fim e fica selecionada
    vista.selecionar([])
    assert _ordem_na_tela(vista) == esperado()
    # sem vão de ordem entre os vizinhos de um objeto que volta no meio: a vista renumera tudo
    vista.selecionar(["C"])
    vista.comando(cd.apagar)
    vista._ordem["A"] = vista._ordem["P"] + 1e-7
    vista.desfazer()
    assert _ordem_na_tela(vista) == esperado()
    assert [vista._ordem[k] for k in ("P", "C", "A")] == [0.0, 1.0, 2.0]


def test_ferramenta_linha_pelos_cliques_enter_e_volta_ao_selecionar(vista, qtbot):
    """P.2a: Linha por cliques com snap (a ponta (2, 0) da polilinha P), prévia elástica, U e Enter num passo só de
    desfazer; no fim, o Selecionar."""
    pedidos = []
    vista.pedidoMudou.connect(pedidos.append)
    assert vista.iniciar_ferramenta("Linha", nivel=9)
    vista.clique_esquerdo(_pixel(vista, 2.03, 0.02))                  # snap: Extremidade (2, 0)
    vista.clique_esquerdo(_pixel(vista, 2.0, -1.0))
    vista.clique_esquerdo(_pixel(vista, 3.0, -1.5))
    qtbot.keyClick(vista, Qt.Key.Key_U)                                # tira o (3, −1,5)
    vista.mover_cursor(_pixel(vista, 3.0, -1.0))
    assert len(vista._itens_previa) == 2                               # trecho feito + elástico até o cursor
    n = len(vista.doc.objetos)
    qtbot.keyClick(vista, Qt.Key.Key_Return)
    novos = vista.doc.objetos[n:]
    assert [o.primitiva.pontos for o in novos] == [[pytest.approx((2.0, 0.0)), pytest.approx((2.0, -1.0))]]
    assert vista.ferramenta is None and not vista._itens_previa and pedidos[-1] == "" and "Próximo ponto" in pedidos
    vista.desfazer()
    assert len(vista.doc.objetos) == n


def test_ferramenta_de_edicao_pede_selecao_e_botao_direito_e_esc(vista, qtbot):
    avisos = []
    vista.comandoRecusado.connect(avisos.append)
    # sem seleção, o Mover pede os objetos antes (pedido do Eng. Rodrigo, 24/11/2026 22h39: «a ordem de utilização de
    # um comando não importa»; antes recusava com «Selecione os objetos antes do comando»); Esc desiste
    assert vista.iniciar_ferramenta("Mover") and vista._escolha is not None
    qtbot.keyClick(vista, Qt.Key.Key_Escape)
    assert vista.ferramenta is None and vista._escolha is None
    vista.selecionar(["C"])
    assert vista.iniciar_ferramenta("Mover")
    vista.clicar_ponto((4.0, 0.5))
    vista.clicar_ponto((5.0, 1.5))
    assert vista.doc.objetos[1].primitiva.pontos == [(5.0, 1.5)] and vista.ferramenta is None
    vista.iniciar_ferramenta("Polilinha")
    for p in [(0.0, 5.0), (1.0, 5.0), (1.0, 6.0)]:
        vista.clicar_ponto(p)
    n = len(vista.doc.objetos)
    qtbot.mouseClick(vista.canvas.viewport(), Qt.MouseButton.RightButton, pos=_pixel(vista, 1.0, 6.0).toPoint())
    assert len(vista.doc.objetos) == n + 1 and vista.ferramenta is None
    assert vista.doc.objetos[-1].nivel == 9          # o nível 1 está escondido: vai para o primeiro livre
    vista.iniciar_ferramenta("Círculo")
    vista.clicar_ponto((0.0, 0.0))
    qtbot.keyClick(vista, Qt.Key.Key_Escape)                           # Esc cancela sem criar
    assert vista.ferramenta is None and len(vista.doc.objetos) == n + 1
    vista.iniciar_ferramenta("Linha")
    vista.alternar_plotagem()                                          # nas fôrmas não se desenha
    assert vista.ferramenta is None
    assert not vista.iniciar_ferramenta("Linha")


def test_teclas_com_comando_em_curso(vista, qtbot):
    """Revisão da P.2a: Ctrl+C não fecha a polilinha e Delete não apaga a seleção com um comando em curso."""
    vista.selecionar(["C"])
    vista.iniciar_ferramenta("Mover")
    vista.setFocus()
    qtbot.keyClick(vista, Qt.Key.Key_Delete)
    assert any(o.id == "C" for o in vista.doc.objetos) and vista.ferramenta is not None
    vista.iniciar_ferramenta("Polilinha")
    for p in [(0.0, 5.0), (1.0, 5.0), (1.0, 6.0)]:
        vista.clicar_ponto(p)
    qtbot.keyClick(vista, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert vista.ferramenta is not None
    qtbot.keyClick(vista, Qt.Key.Key_C)
    assert vista.ferramenta is None and vista.doc.objetos[-1].primitiva.fechada


def test_ferro_aparece_pelo_eixo_com_snap_grips_e_mover(qtbot):
    # P.3d1: o ferro em L (0,0)-(1,0)-(1,0,5) é desenhado pelo eixo, dá snap nos vértices, mostra os três grips e
    # anda pelo comando com desfazer
    from estructo.desenho.ferro_desenho import Ferro
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(ferro=Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.5)],
                                                                    bitola=10.0), id="F")])
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)
    assert "F" in v.itens
    ref = dv.referencias_do_documento(doc)
    assert (1.0, 0.0) in [tuple(p) for p in ref.pontos]
    v.selecionar(["F"])
    # os vértices e o meio do corpo (o grip que leva a barra na perpendicular, pedido de 26/11/2026)
    assert v.vertices_do_grip() == ("F", [(0.0, 0.0), (1.0, 0.0), (1.0, 0.5), (0.5, 0.0)])
    v.comando_documento(cd.mover, ["F"], 1.0, 0.0)
    assert doc.objetos[0].ferro.pontos[0] == (1.0, 0.0)
    v.desfazer()
    assert doc.objetos[0].ferro.pontos[0] == (0.0, 0.0)


def test_ferro_desenhado_com_dobra_faixa_e_textos(qtbot):
    # P.3d2: o item do ferro tem o traço do eixo com o arco e a faixa, e os dois textos (faixa e chamada) como filhos
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(pontos=[(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)], bitola=5.0, aco="60A", uso="estribo", fechada=True,
              marca=3, faixa=[(1.0, 0.0), (1.0, 1.44), 0.18])
    doc = dd.DocumentoDesenho(escala=50, objetos=[dd.ObjetoDesenho(ferro=f, id="E")])
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)
    item = v.itens["E"]
    textos = sorted(c.text() for c in item.childItems() if isinstance(c, QGraphicsSimpleTextItem))
    assert textos == ["9 N3 ø 5 C/18", "N3 ø 5 C=142"]
    from PySide6.QtWidgets import QGraphicsPathItem
    r = item.path().boundingRect()            # do estribo (0..0,2) até a faixa com o marcador (1 + 0,0375)
    for filho in item.childItems():           # 16/11/2026: na tela a faixa é filha do traço (verde, a barra ciano)
        if isinstance(filho, QGraphicsPathItem):
            r = r.united(filho.path().boundingRect())
    assert r.left() == pytest.approx(0.0, abs=1e-9) and r.right() == pytest.approx(1.0375, abs=1e-6)


def test_grips_do_ferro_incluem_a_faixa(qtbot):
    # P.3d4: o estribo com faixa mostra um grip por vértice do eixo e dois nas pontas da faixa
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(pontos=[(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)], bitola=5.0, aco="60A", uso="estribo", fechada=True,
              faixa=[(1.0, 0.0), (1.0, 1.44), 0.18])
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(ferro=f, id="E")])
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)
    v.selecionar(["E"])
    assert v.vertices_do_grip()[1][-2:] == [(1.0, 0.0), (1.0, 1.44)]
    assert len(v.grips_vertice) == 6


def test_tabela_de_ferros_acompanha_o_ferro(qtbot):
    # P.3g2: a tabela é desenhada com os ferros de agora; editar o ferro refaz a tabela sem tocar nela
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from estructo.desenho.ferro_desenho import Ferro
    from estructo.desenho.relacao_ferros import TabelaFerros
    from estructo.desenho.tabela_aco import TEXTOS_CABECALHO as CABECALHO_TABELA
    f = Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10.0, marca=1, quantidade=3, tipo="reto")
    doc = dd.DocumentoDesenho(escala=50, objetos=[dd.ObjetoDesenho(ferro=f, id="F"),
                                                  dd.ObjetoDesenho(tabela=TabelaFerros(origem=(3.0, 2.0)), id="T")])
    v = dv.VistaDocumento(doc)
    qtbot.addWidget(v)

    def corpo():
        filhos = [c for c in v.itens["T"].childItems() if isinstance(c, QGraphicsSimpleTextItem)]
        return [c.text() for c in filhos][len(CABECALHO_TABELA):]
    assert corpo() == ["50A", "1", "10", "3", "200", "600"]
    v.comando_documento(cd.editar_ferro, "F", quantidade=5)
    assert corpo() == ["50A", "1", "10", "5", "200", "1000"]
    v.desfazer()
    assert corpo() == ["50A", "1", "10", "3", "200", "600"]
    v.selecionar(["T"])
    assert v.vertices_do_grip() == ("T", [(3.0, 2.0)])
    assert (3.0, 2.0) in [tuple(p) for p in dv.referencias_do_documento(doc).insercoes]
