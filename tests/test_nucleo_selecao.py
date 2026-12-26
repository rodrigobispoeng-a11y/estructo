"""P.1b: seleção do núcleo 2D sem a planta (ADR-0007). Oráculos geométricos à mão em cada teste."""
import pytest
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsRectItem, QGraphicsScene, QVBoxLayout

from estructo_ui.desenho2d import CanvasDesenho2D, VistaDesenho2D
from estructo_ui.desenho2d import selecao as sel
from estructo_ui.planta import vista as vp


def _v(pontos, fechar=False) -> QPainterPath:
    c = QPainterPath(QPointF(*pontos[0]))
    for p in pontos[1:]:
        c.lineTo(QPointF(*p))
    if fechar:
        c.closeSubpath()
    return c


class _Editor(VistaDesenho2D):
    """Linha L de (0, 0) a (10, 0) e quadrado Q de (20, 0) a (22, 2), cada um com o ID no dado 0."""

    def __init__(self):
        super().__init__()
        self.cena = QGraphicsScene(self)
        self.cena.setSceneRect(-1e4, -1e4, 2e4, 2e4)
        for ident, caminho in (("L", _v([(0, 0), (10, 0)])), ("Q", _v([(20, 0), (22, 0), (22, 2), (20, 2)], True))):
            item = self.cena.addPath(caminho, QPen(Qt.GlobalColor.black, 0))
            item.setData(0, ident)
        self.canvas = CanvasDesenho2D(self)
        self.canvas.setScene(self.cena)
        QVBoxLayout(self).addWidget(self.canvas)
        self.resize(600, 300)


@pytest.fixture
def editor(qtbot):
    e = _Editor()
    qtbot.addWidget(e)
    e.show()
    qtbot.waitExposed(e)
    e.enquadrar()
    return e


def _pixel(e, x, y) -> QPointF:
    return QPointF(e.canvas.mapFromScene(QPointF(x, y)))


def test_traco_aberto_nao_vira_poligono():
    """V de (0, 0) a (4, 4) a (8, 0): a caixa de (3,5; 0,5) a (4,5; 1,5) fica dentro do triângulo que o Qt fecharia,
    mas longe dos dois traços (em x = 3,5 o traço está em y = 3,5)."""
    v = _v([(0, 0), (4, 4), (8, 0)])
    caixa = QRectF(3.5, 0.5, 1.0, 1.0)
    assert v.intersects(caixa)                       # o Qt fecha o caminho
    assert not sel.caminho_cruza(v, caixa)
    assert sel.caminho_cruza(v, QRectF(1.5, 1.5, 1.0, 1.0))      # cruza o primeiro traço em (2, 2)
    assert sel.caminho_cruza(v, QRectF(-1, -1, 10, 10))           # tudo dentro


def test_janela_e_cruzamento():
    formas = [_v([(0, 0), (2, 0)]), _v([(0, 1), (2, 1)])]        # caixa das formas: (0, 0) a (2, 1)
    assert sel.pega_na_caixa(formas, QRectF(-0.1, -0.1, 2.2, 1.2), janela=True)
    assert not sel.pega_na_caixa(formas, QRectF(-0.1, -0.1, 2.2, 0.5), janela=True)    # só a de baixo dentro
    assert sel.pega_na_caixa(formas, QRectF(-0.1, -0.1, 2.2, 0.5), janela=False)       # cruza a de baixo
    assert not sel.pega_na_caixa(formas, QRectF(3, 3, 1, 1), janela=False)
    assert not sel.pega_na_caixa([], QRectF(-10, -10, 20, 20), janela=True)


def test_clique_no_traco_e_no_raio(editor):
    """Sobre a linha escolhe L; a 3 px dela ainda escolhe (raio de 5 px); a 9 px, nada. Dentro do quadrado fechado
    escolhe Q (a forma do caminho fechado é a área)."""
    ident = lambda item: item.data(0) or ""                                       # noqa: E731
    assert editor.ident_no_pixel(_pixel(editor, 5.0, 0.0), ident) == "L"
    perto = _pixel(editor, 5.0, 0.0) + QPointF(0, 3)
    assert editor.ident_no_pixel(perto, ident) == "L"
    longe = _pixel(editor, 5.0, 0.0) + QPointF(0, 9)
    assert editor.ident_no_pixel(longe, ident) == ""
    assert editor.ident_no_pixel(_pixel(editor, 21.0, 1.0), ident) == "Q"      # o caminho fechado pega por dentro


def test_distancia_ao_traco():
    item = QGraphicsPathItem(_v([(0, 0), (10, 0)]))
    item.setPen(QPen(Qt.GlobalColor.black, 0))           # traço fino: a forma é o próprio traço (sem a espessura)
    assert sel.distancia_ao_traco(item, (5.0, 2.0)) == pytest.approx(2.0)
    assert sel.distancia_ao_traco(item, (13.0, 4.0)) == pytest.approx(5.0)       # da ponta (10, 0): 3-4-5


def test_caixa_pela_direcao_e_pintura(editor):
    a, b = _pixel(editor, 1.0, 1.0), _pixel(editor, 3.0, -1.0)
    ret, janela = editor.retangulo_da_caixa(a, b)
    assert janela and ret.left() == pytest.approx(1.0, abs=0.1) and ret.right() == pytest.approx(3.0, abs=0.1)
    ret2, janela2 = editor.retangulo_da_caixa(b, a)
    assert not janela2 and ret2 == ret
    item = QGraphicsRectItem()
    editor.pintar_caixa(item, ret, True, "#1F5BB5")
    assert item.pen().style() == Qt.PenStyle.SolidLine and item.brush().color().alpha() == 30 and item.isVisible()
    editor.pintar_caixa(item, ret, False, "#1F5BB5")
    assert item.pen().style() == Qt.PenStyle.DashLine


def test_brilhos():
    item = QGraphicsPathItem()
    cor = QColor("#00FFFF")
    cor.setAlpha(90)
    sel.SelecaoNucleo.brilho_cheio(item, _v([(0, 0), (1, 0), (1, 1)], True), 5.0, cor)
    assert item.pen().style() == Qt.PenStyle.NoPen and item.brush().color() == cor and item.zValue() == 5.0
    sel.SelecaoNucleo.brilho_pontilhado(item, _v([(0, 0), (1, 0)]), 6.0, cor)
    assert item.pen().style() == Qt.PenStyle.CustomDashLine and item.brush().style() == Qt.BrushStyle.NoBrush


def test_a_planta_usa_a_selecao_do_nucleo():
    assert vp._caminho_cruza is sel.caminho_cruza and vp._descendentes is sel.descendentes
    assert vp.RAIO_CLIQUE_PX == sel.RAIO_CLIQUE_PX == 5
    assert issubclass(vp.VistaPlanta, sel.SelecaoNucleo)
