"""P.1d2: grips e linhas temporárias do núcleo 2D sem a planta (ADR-0007). Oráculos à mão em cada teste."""
import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsScene, QVBoxLayout

from estructo.geometria import formas as fm
from estructo_ui.desenho2d import CanvasDesenho2D, VistaDesenho2D
from estructo_ui.desenho2d import grips as gr
from estructo_ui.desenho2d import temporarias as tp
from estructo_ui.planta import vista as vp


class _Editor(VistaDesenho2D):
    def __init__(self):
        super().__init__()
        self.cena = QGraphicsScene(self)
        self.cena.setSceneRect(-1e4, -1e4, 2e4, 2e4)
        self.canvas = CanvasDesenho2D(self)
        self.canvas.setScene(self.cena)
        QVBoxLayout(self).addWidget(self.canvas)
        self.resize(600, 400)


@pytest.fixture
def editor(qtbot):
    e = _Editor()
    qtbot.addWidget(e)
    e.show()
    qtbot.waitExposed(e)
    e._aplicar_escala(100.0)                   # 100 px por metro
    e._mover_centro(0.0, 0.0)
    return e


def _pixel(e, x, y) -> QPointF:
    return QPointF(e.canvas.mapFromScene(QPointF(x, y)))


def test_a_planta_usa_o_grip_do_nucleo():
    assert vp.GRIP_PX == gr.GRIP_PX == 9
    assert gr.FOLGA_GRIP_PX == 6.5              # 9 / 2 + 2
    assert issubclass(vp.VistaPlanta, gr.GripsNucleo) and issubclass(vp.VistaPlanta, tp.TemporariasNucleo)
    assert vp.VistaPlanta.z_temporarias == vp.Z_MARCADOR - 1


def test_grips_criados_nos_pontos_com_indice(editor):
    itens = editor.criar_grips([(0.0, 0.0), (1.0, 0.0)], "#FF0000", z=10)
    assert [(g.pos().x(), g.pos().y(), g.data(1), g.data(2), g.zValue()) for g in itens] == [
        (0.0, 0.0, "grip", 0, 10), (1.0, 0.0, "grip", 1, 10)]
    assert itens[0].rect().width() == gr.GRIP_PX - 2
    gr.remover_itens(editor.cena, itens)
    assert all(g.scene() is None for g in itens)


def test_clique_pega_o_grip_na_folga(editor):
    g, = editor.criar_grips([(1.0, 1.0)], "#FF0000")
    centro = _pixel(editor, 1.0, 1.0)
    # folga de 6,5 px nas duas direções: 6 px pega, 7 px não
    assert editor.no_grip_item(g, centro + QPointF(6, -6))
    assert not editor.no_grip_item(g, centro + QPointF(7, 0))
    g.setVisible(False)
    assert not editor.no_grip_item(g, centro)


def test_grips_sobrepostos_vale_o_mais_perto_no_modelo(editor):
    # 2 cm entre os pontos = 2 px na tela: os dois na folga; o cursor 1,5 px à direita do primeiro fica a 0,5 px do
    # segundo, que é o mais perto
    itens = editor.criar_grips([(0.0, 0.0), (0.02, 0.0)], "#FF0000")
    assert editor.indice_do_grip(_pixel(editor, 0.0, 0.0) + QPointF(2, 0), itens) == 1
    assert editor.indice_do_grip(_pixel(editor, 0.0, 0.0) + QPointF(-1, 0), itens) == 0
    assert editor.indice_do_grip(_pixel(editor, 0.0, 0.0) + QPointF(30, 0), itens) is None


def test_brilho_do_grip_sob_o_cursor_e_volta(editor):
    a, b = editor.criar_grips([(0.0, 0.0), (1.0, 0.0)], "#00FF00")
    alvo = editor.grip_sob_cursor(_pixel(editor, 1.0, 0.0) + QPointF(3, 3), [a, b])
    assert alvo is b
    editor.brilhar_grip(alvo)
    assert b.scale() == gr.ESCALA_BRILHO and b.brush().color() == QColor("#FFFFFF")
    editor.brilhar_grip(a)
    assert b.scale() == 1.0 and b.brush().color() == QColor("#00FF00")
    editor.brilhar_grip(None)
    assert a.scale() == 1.0 and editor._grip_brilhando is None


def test_linha_temporaria_da_snap_e_some_no_enquadrar(editor):
    editor.adicionar_forma_temporaria(fm.Forma("Linha", ((0.0, 0.0), (2.0, 0.0))))
    assert editor.linhas_temporarias == [((0.0, 0.0), (2.0, 0.0))]
    assert set(editor.referencias.pontos) == {(0.0, 0.0), (2.0, 0.0)}
    itens = [i for i in editor.cena.items() if i.data(1) == tp.DADO_TEMPORARIA]
    assert len(itens) == 1 and itens[0].pen().isCosmetic()
    editor.enquadrar()
    assert not editor.tem_temporarias
    assert not [i for i in editor.cena.items() if i.data(1) == tp.DADO_TEMPORARIA]
    assert editor.referencias.pontos == ()


def test_circulo_temporario_da_centro_e_nao_da_ponta_nos_segmentos(editor):
    editor.adicionar_forma_temporaria(fm.circulo((1.0, 1.0), (2.0, 1.0)))
    assert editor.linhas_temporarias == [] and editor.curvas_temporarias
    assert editor.referencias.pontos == ()                 # os trechos da curva não dão Extremidade
    assert editor.referencias.circulos and editor.referencias.circulos[0][1] == pytest.approx(1.0)
