"""P.1a: vista 2D do núcleo do editor gráfico, sozinha (sem a planta) e como base da planta (ADR-0007)."""
import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QGraphicsScene, QVBoxLayout

from estructo import planta as pl
from estructo_ui.desenho2d import CanvasDesenho2D, VistaDesenho2D
from estructo_ui.desenho2d import vista as nv
from estructo_ui.planta import vista as vp

PX = 1.5     # o centerOn do Qt arredonda o centro ao pixel: tolerância de 1,5 px


class _Editor(VistaDesenho2D):
    """Uma aplicação mínima: cena com um retângulo de 4 m × 2 m com o canto em (10, 20)."""

    def __init__(self):
        super().__init__()
        self.redesenhos = 0
        self.limpezas = 0
        self.cena = QGraphicsScene(self)
        self.cena.setSceneRect(-1e5, -1e5, 2e5, 2e5)
        self.cena.addRect(10.0, 20.0, 4.0, 2.0, QPen(Qt.GlobalColor.black, 0))   # traço fino: a caixa é a do retângulo
        self.canvas = CanvasDesenho2D(self)
        self.canvas.setScene(self.cena)
        QVBoxLayout(self).addWidget(self.canvas)
        self.resize(500, 400)

    def redesenhar(self):
        self.redesenhos += 1

    def limpar_linhas_temporarias(self):
        self.limpezas += 1


@pytest.fixture
def editor(qtbot):
    e = _Editor()
    qtbot.addWidget(e)
    e.show()
    qtbot.waitExposed(e)
    return e


def test_enquadrar_centra_a_cena_com_margem(editor):
    """Oráculo: viewport L×A px; caixa 4 m × 2 m → escala = min(L/4, A/2)·(1 − 2·0,08); centro (12, 21)."""
    editor.enquadrar()
    vp_ = editor.canvas.viewport().rect()
    assert editor.escala() == pytest.approx(min(vp_.width() / 4.0, vp_.height() / 2.0) * 0.84)
    assert editor._centro() == pytest.approx((12.0, 21.0), abs=PX / editor.escala())
    assert editor.limpezas >= 1


def test_zoom_no_cursor_mantem_o_ponto_parado(editor):
    editor.enquadrar()
    pixel = QPointF(120.0, 90.0)
    antes = editor._modelo_no_pixel(pixel.x(), pixel.y())
    e0 = editor.escala()
    editor.zoom_em(pixel, 2.0)
    assert editor.escala() == pytest.approx(2 * e0)
    assert editor._modelo_no_pixel(pixel.x(), pixel.y()) == pytest.approx(antes, abs=PX / editor.escala())
    editor.zoom_em(pixel, 1e12)                       # limite
    assert editor.escala() == nv.ESCALA_MAX


def test_y_para_cima_e_arrasto(editor):
    """y do modelo cresce para cima: o pixel de baixo tem y menor. Arrastar d px move o centro d/escala m."""
    editor.enquadrar()
    cima = editor._modelo_no_pixel(100.0, 50.0)
    baixo = editor._modelo_no_pixel(100.0, 150.0)
    assert baixo[1] < cima[1] and cima[1] - baixo[1] == pytest.approx(100.0 / editor.escala())
    c0 = editor._centro()
    editor.arrastar(30.0, -20.0)
    c1 = editor._centro()
    assert (c0[0] - c1[0], c1[1] - c0[1]) == pytest.approx((30.0 / editor.escala(), -20.0 / editor.escala()),
                                                           abs=PX / editor.escala())


def test_estado_da_vista_volta_igual(editor):
    editor.enquadrar()
    estado = editor.estado_da_vista()
    editor.zoom_em(QPointF(10.0, 10.0), 3.0)
    editor.arrastar(50.0, 50.0)
    editor.restaurar_vista(estado)
    assert editor.estado_da_vista()[0] == pytest.approx(estado[0])
    assert editor.estado_da_vista()[1] == pytest.approx(estado[1], abs=PX / estado[0])


def test_escala_1_n_so_muda_as_anotacoes(editor):
    """Oráculo: o fator das anotações é proporcional a N (altura no papel × N/1000); o zoom não muda."""
    editor.enquadrar()
    zoom = editor.escala()
    k50 = editor.fator_anotacao()
    editor.definir_escala(100)
    assert editor.denominador() == 100.0
    assert editor.fator_anotacao() == pytest.approx(2 * k50)
    assert editor.escala() == zoom and editor.redesenhos == 1
    editor.definir_escala(0)                            # inválida: nada muda
    assert editor.denominador() == 100.0 and editor.redesenhos == 1


def test_botao_do_meio_e_roda_no_canvas(editor, qtbot):
    editor.enquadrar()
    e0 = editor.escala()
    vp_ = editor.canvas.viewport()
    c0 = editor._centro()
    qtbot.mousePress(vp_, Qt.MouseButton.MiddleButton, pos=vp_.rect().center())
    qtbot.mouseMove(vp_, vp_.rect().center() + QPointF(40, 0).toPoint())
    qtbot.mouseRelease(vp_, Qt.MouseButton.MiddleButton, pos=vp_.rect().center() + QPointF(40, 0).toPoint())
    assert editor._centro()[0] == pytest.approx(c0[0] - 40.0 / e0, abs=PX / e0)
    assert editor.canvas._arrasto is None
    assert editor.escala() == e0


class _Pintor:
    """Conta as linhas que a grade pede (o QPainter de verdade não diz o que desenhou)."""

    def __init__(self):
        self.linhas = 0

    def setPen(self, _caneta):  # noqa: N802
        pass

    def drawLine(self, _a, _b):  # noqa: N802
        self.linhas += 1

    def drawLines(self, linhas):  # noqa: N802 (IU.F133: a grade pede as linhas numa chamada)
        self.linhas += len(linhas)


class _EditorNoPapel(_Editor):
    @property
    def modo_plotagem(self):
        return True


def test_grade_some_no_plotagem_e_passo_pelo_zoom(editor, qtbot):
    from PySide6.QtCore import QRectF
    assert editor.passo_da_grade() == pl.passo_grade(1.0 / editor.escala())
    assert not editor.modo_plotagem and editor.cores["x"] == nv.CORES_APOIO[False]["x"]
    retangulo = QRectF(0.0, 0.0, 10 * editor.passo_da_grade(), 10 * editor.passo_da_grade())
    pintor = _Pintor()
    editor.desenhar_grade(pintor, retangulo)
    assert pintor.linhas > 2                        # grade e os dois eixos da origem
    editor._definir_grade(False)
    pintor = _Pintor()
    editor.desenhar_grade(pintor, retangulo)
    assert pintor.linhas == 2                       # só os eixos da origem
    papel = _EditorNoPapel()
    qtbot.addWidget(papel)
    pintor = _Pintor()
    papel.desenhar_grade(pintor, retangulo)
    assert pintor.linhas == 0 and papel.fundo_pintado().name() == "#ffffff"


def test_a_planta_e_uma_aplicacao_do_nucleo(qtbot):
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    assert isinstance(planta, VistaDesenho2D) and isinstance(planta.canvas, CanvasDesenho2D)
    assert vp.ESCALA_MIN == nv.ESCALA_MIN and vp.ESCALA_MAX == nv.ESCALA_MAX
    # a planta sobrescreve o que Enquadrar mostra, as cores e o desenho, não o zoom
    assert vp.VistaPlanta._caixa_total is not VistaDesenho2D._caixa_total
    assert vp.VistaPlanta.zoom_em is VistaDesenho2D.zoom_em


@pytest.mark.parametrize("tamanho", [(600, 401), (601, 400)])
def test_o_arrasto_acompanha_o_mouse_sem_escorregar(editor, tamanho):
    """IU.F167: muitos passos pequenos do mouse somam o mesmo caminho na tela. Oráculo: a soma dos passos, à mão (60
    passos de (+2, −1) e a volta em passos de (−1, +1)). Antes, cada passo escorregava até 1 px por eixo."""
    vista = editor
    vista.resize(*tamanho)
    vista.zoom_em(QPointF(120.0, 90.0), 2.0)
    t = vista.canvas.viewportTransform()
    x0, y0 = t.dx(), t.dy()
    for _ in range(60):
        vista.arrastar(2, -1)
    t = vista.canvas.viewportTransform()
    assert (t.dx() - x0, t.dy() - y0) == (120, -60)
    for _ in range(60):
        vista.arrastar(-1, 1)
    t = vista.canvas.viewportTransform()
    assert (t.dx() - x0, t.dy() - y0) == (60, 0)
    # posição do mouse em fração de ponto (tela em 150 %): a fração não se perde
    for _ in range(30):
        vista.arrastar(1 / 3, 2 / 3)
    t = vista.canvas.viewportTransform()
    assert abs(t.dx() - x0 - 70) <= 1 and abs(t.dy() - y0 - 20) <= 1
