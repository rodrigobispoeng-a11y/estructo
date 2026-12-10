"""Pedidos do Eng. Rodrigo de 11/11/2026 08h59: o brilho de pré-seleção não apaga o eixo das vigas por onde passa; a
marca de nível da laje com o traço mais curto e o texto junto do círculo."""
import pytest
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo_ui.planta.vista import FOLGA_TRACO_NIVEL, TEXTO_NIVEL_X, Z
from tests.test_cortes_edicao import _janela
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def test_brilho_fica_abaixo_dos_eixos_e_dos_pilares(qtbot):
    """Viga sob o cursor: o brilho fica entre o preenchimento da viga (Z 2) e o eixo dela (Z 2,5), abaixo dos pilares
    (Z 3); laje sob o cursor: abaixo das vigas (Z 2), com os eixos por cima. Pilar: acima da seção do pilar."""
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    figs = [f for f in planta.figuras if f.camada == "ativo"]
    eixos = [i for i in planta.cena.items() if i.data(1) == "eixo"]
    assert eixos and all(i.zValue() == Z["Viga"] + 0.5 for i in eixos)
    viga = next(f for f in figs if f.tipo == "Viga" and len(f.eixo) == 2)
    meio = ((viga.eixo[0][0] + viga.eixo[1][0]) / 2, (viga.eixo[0][1] + viga.eixo[1][1]) / 2)
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(*meio)))
    assert planta.brilho_id == viga.elemento_id
    assert Z["Viga"] < planta.brilho.zValue() < Z["Viga"] + 0.5 < Z["Pilar"]
    laje = next(f for f in figs if f.tipo == "Laje")
    planta.apagar_brilho()
    # longe do título (sobre o título o brilho é o pontilhado dele, pedido de 11/11/2026 18h27)
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(laje.posicao_rotulo[0] + 1.0, laje.posicao_rotulo[1] + 1.0)))
    assert planta.brilho_id == laje.elemento_id
    assert Z["Laje"] < planta.brilho.zValue() < Z["Viga"]


def test_marca_de_nivel_curta_com_o_texto_junto_do_circulo(janela_planta):  # noqa: F811
    """O texto começa em 7 (raio 5 + 2) e o traço acaba 3 unidades depois do fim do texto (antes ia até 68, fixo)."""
    janela, planta, ed, tipo = janela_planta
    assert planta.marcas_nivel_itens
    for marca in planta.marcas_nivel_itens.values():
        texto = next(t for t in marca.childItems() if isinstance(t, QGraphicsSimpleTextItem))
        assert texto.pos().x() == TEXTO_NIVEL_X
        fim = texto.pos().x() + texto.boundingRect().width() + FOLGA_TRACO_NIVEL
        assert marca.path().boundingRect().right() == pytest.approx(fim) and fim < 68   # soma em ponto flutuante


def test_eixo_da_viga_continua_na_cena_depois_do_brilho(qtbot):
    """Bug de 08h59: o brilho (elemento_em) apagava da cena o eixo da viga sob o cursor (PySide 6.12: parentItem() num
    item de topo passa a posse ao Python e o item some na coleta). Os 8 eixos continuam depois do brilho."""
    import gc
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()

    def eixos():
        gc.collect()
        return len([i for i in planta.cena.items() if i.data(1) == "eixo"])
    n = eixos()
    assert n == len(tipo.vigas)
    pos = planta.canvas.mapFromScene(QPointF(3.0, 5.0))           # meio da V2
    planta.elemento_em(pos)
    planta.mover_cursor(pos)
    planta.apagar_brilho()
    assert eixos() == n


def test_brilho_contorna_vigas_e_pilares(qtbot):
    """Pedido de 09h05. Laje L1 (0;0)–(4,5;5): o brilho não pinta o centro do P1 (0;0), nem o meio da V1 (2;0), nem o da
    V4 (0;2,5); pinta o meio da laje. Viga V2 (y = 5): o brilho não pinta o centro do P2/P5 (0;5) e pinta (2;5)."""
    janela, planta, ed, tipo = _janela(qtbot)
    janela.show()
    figs = [f for f in planta.figuras if f.camada == "ativo"]
    l1 = next(f for f in figs if f.tipo == "Laje" and f.nome == "L1")
    # longe do título (sobre o título o brilho é o pontilhado dele, pedido de 11/11/2026 18h27)
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(l1.posicao_rotulo[0] + 1.0, l1.posicao_rotulo[1] + 1.0)))
    assert planta.brilho_id == l1.elemento_id
    caminho = planta.brilho.path()
    assert caminho.contains(QPointF(2.25, 2.5))
    for x, y in ((0.0, 0.0), (2.0, 0.0), (0.0, 2.5)):
        assert not caminho.contains(QPointF(x, y)), (x, y)
    v2 = next(f for f in figs if f.tipo == "Viga" and f.nome == "V2")
    planta.apagar_brilho()
    planta.mover_cursor(planta.canvas.mapFromScene(QPointF(3.0, 5.0)))
    assert planta.brilho_id == v2.elemento_id
    caminho = planta.brilho.path()
    assert caminho.contains(QPointF(2.0, 5.0)) and not caminho.contains(QPointF(0.0, 5.0))


def test_trecho_que_morre_da_variacao_de_secao_e_solido(qtbot):
    """Pedido de 09h07: no pilar com variação de seção, a parte da seção de baixo que acaba no pavimento é cinza sólido
    (como o pilar que morre), sem a hachura inclinada; a hachura fica só na parte da de cima fora da de baixo."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPainterPath, QPolygonF
    from tests.test_vista_planta import _pav, edificio_exemplo
    from estructo_ui.planta.vista import VistaPlanta
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.resize(900, 650)
    v.show()
    ed = edificio_exemplo()
    v.carregar(ed, _pav(ed, "Cobertura").id)
    com_variacao = [f for f in v.figuras if f.tipo == "Pilar" and f.contorno_abaixo and f.camada == "ativo"]
    assert com_variacao
    conferidos = 0
    for f in com_variacao:
        def anel(pts):
            c = QPainterPath()
            c.addPolygon(QPolygonF([QPointF(*p) for p in pts]))
            c.closeSubpath()
            return c
        morre = anel(f.contorno_abaixo).subtracted(anel(f.contornos[0]))
        item = v.itens[f.elemento_id][0]
        filhos = {c.data(1): c for c in item.childItems()}
        abaixo = filhos["secao_abaixo"]
        assert abaixo.brush().style() == Qt.BrushStyle.SolidPattern
        if morre.isEmpty():
            continue
        hachura = filhos.get("hachura_clara")
        lo, up = anel(f.contorno_abaixo).boundingRect(), anel(f.contornos[0]).boundingRect()
        candidatos = [QPointF(lo.center().x(), (lo.top() + up.top()) / 2),
                      QPointF(lo.center().x(), (lo.bottom() + up.bottom()) / 2),
                      QPointF((lo.left() + up.left()) / 2, lo.center().y()),
                      QPointF((lo.right() + up.right()) / 2, lo.center().y())]
        meio = next((q for q in candidatos if morre.contains(q)), None)
        assert meio is not None
        assert hachura is None or not hachura.path().contains(meio)
        conferidos += 1
    assert conferidos


def test_hachura_de_desnivel_pelo_esquema(qtbot):
    """Pedidos de 09h10 e 09h12: a laje rebaixada (sacada do exemplo, rebaixo de 5 cm) e a viga com desnível ganham a
    hachura de desnível; cor, opacidade e padrão vêm das partes "desnivel_negativo" e "desnivel_positivo" do esquema.
    Padrão: cinza-claro (nível 254 na tela), 55 % transparente; − sólida, + cruzada diagonal. Mudando a sobreposição do
    edifício para nível 1 (vermelho), 0 % e "Diagonal", o pincel segue."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor
    from estructo.desenho import esquema_plotagem as ep
    from tests.test_vista_planta import _pav, edificio_exemplo
    from estructo_ui.planta.vista import VistaPlanta
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.resize(900, 650)
    v.show()
    ed = edificio_exemplo()
    v.carregar(ed, _pav(ed, "Tipo").id)

    def pincel(nome):
        f = next(x for x in v.figuras if x.nome == nome and x.camada == "ativo")
        h = next(c for c in v.itens[f.elemento_id][0].childItems() if c.data(1) == "hachura_clara")
        return h.brush()
    sacada = next(f for f in v.figuras if f.tipo == "Laje" and f.camada == "ativo" and f.desnivel is not None)
    b = pincel(sacada.nome)
    esperado = QColor(ep.cor_aci(254, v.fundo_e_escuro()))
    assert b.style() == Qt.BrushStyle.SolidPattern and b.color().rgb() == esperado.rgb()
    assert b.color().alpha() == round(255 * 45 / 100)
    ed.esquema_plotagem = {"partes": {"Laje": {"desnivel_negativo": {"modelador": {
        "hachura_nivel": 1, "hachura_transparencia": 0, "hachura_padrao": "Diagonal"}}}}}
    v.redesenhar()
    b = pincel(sacada.nome)
    assert b.style() == Qt.BrushStyle.BDiagPattern and b.color().name() == "#ff0000" and b.color().alpha() == 255
    v.carregar(ed, _pav(ed, "Cobertura").id)
    assert pincel("V20").style() == Qt.BrushStyle.DiagCrossPattern          # desnível +: cruzada diagonal


def test_janela_do_esquema_edita_o_padrao_da_hachura(qtbot):
    """A coluna "Padrão da hachura" da janela do esquema grava só a diferença (a parte do rebaixo da laje)."""
    from estructo_ui.janelas.esquema_plotagem import JanelaEsquemaPlotagem
    j = JanelaEsquemaPlotagem({})
    qtbot.addWidget(j)
    i = j.linha_da_parte("Laje", "desnivel_negativo")
    assert j.tabela_partes.cellWidget(i, 8).currentText() == "Sólida"
    j.tabela_partes.cellWidget(i, 8).setCurrentText("Cruzada")
    assert j.sobreposicao() == {"partes": {"Laje": {"desnivel_negativo": {"modelador": {"hachura_padrao": "Cruzada"}}}}}
    assert not j.tabela_partes.cellWidget(j.linha_da_parte("Laje", "titulo"), 8).isEnabled()


def test_hachura_de_desnivel_da_laje_para_nas_faces_das_vigas(qtbot):
    """D-1620 (Eng. Rodrigo, 10/12/2026, fôrma da Cobertura da OBRA-2: «a hachura deve ir até a face e não até o
    eixo»): o contorno da laje vai aos eixos das vigas, mas a hachura do desnível não entra nas vigas nem nos pilares."""
    from tests.test_vista_planta import _pav, edificio_exemplo
    from estructo_ui.planta.comum import _aneis
    from estructo_ui.planta.vista import VistaPlanta
    v = VistaPlanta()
    qtbot.addWidget(v)
    ed = edificio_exemplo()
    v.carregar(ed, _pav(ed, "Tipo").id)
    sacada = next(f for f in v.figuras if f.tipo == "Laje" and f.camada == "ativo" and f.desnivel is not None)
    h = next(c for c in v.itens[sacada.elemento_id][0].childItems() if c.data(1) == "hachura_clara")
    apoios = [f for f in v.figuras if f.camada == "ativo" and f.tipo in ("Viga", "Pilar") and f.contornos]
    vizinhos = [f for f in apoios if _aneis(f).intersects(_aneis(sacada))]
    assert vizinhos                                   # a laje do exemplo chega ao eixo de alguma viga
    caminho = h.path()
    for f in vizinhos:
        comum = caminho.intersected(_aneis(f)).boundingRect()
        assert comum.width() * comum.height() < 1e-6
    assert caminho.boundingRect().width() > 0         # e a hachura continua lá
