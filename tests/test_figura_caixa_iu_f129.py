"""IU.F129 (16/12/2026): a figura da planta (`_ItemFigura`) sem `boundingRect` em Python.

O Qt pede a caixa a cada item em cada pintura; a resposta em Python custava a ida ao Python por item (~10 ms na
repintura inteira do LAZER da OBRA-7, 3.284 cubetas). A caixa do C++ do QGraphicsPathItem, com caneta, é a de `shape()`
(os anéis da figura); oráculo: a regra de antes, escrita aqui (caixa do caminho unida à da forma do clique). A prova nas
obras reais (pixels de todos os pavimentos iguais à main, caixas iguais) é `tools/bench/caixas_figuras.py`.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QPainterPath, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication, QGraphicsScene  # noqa: E402

from estructo import planta as pl  # noqa: E402
from estructo_ui.planta.comum import _ItemFigura, _ItemFiguraAbaixo, item_da_figura  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _antiga(item) -> QRectF:
    """A caixa de antes (IU.F91): a do caminho unida à da forma do clique."""
    return item.path().boundingRect().united(item._forma.boundingRect())


def _quase(a: QRectF, b: QRectF) -> bool:
    return all(abs(x - y) < 1e-9 for x, y in ((a.left(), b.left()), (a.top(), b.top()), (a.right(), b.right()),
                                              (a.bottom(), b.bottom())))


def _figuras():
    quadrado = ((0.0, 0.0), (0.6, 0.0), (0.6, 0.6), (0.0, 0.6))
    yield pl.Figura("c1", "Cubeta", "", (quadrado,))
    yield pl.Figura("a1", "Abertura", "", (((1.0, 1.0), (1.4, 1.0), (1.4, 1.4), (1.0, 1.4)),))
    # pilar com variação de seção: a seção de baixo, maior, entra na forma do clique
    yield pl.Figura("p1", "Pilar", "P1", (((0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)),),
                    contorno_abaixo=((-0.1, -0.1), (0.3, -0.1), (0.3, 0.6), (-0.1, 0.6)))
    yield pl.Figura("l1", "Laje", "L1", (((0, 0), (5, 0), (5, 4), (0, 4)),),
                    furos=(((1, 1), (2, 1), (2, 2), (1, 2)),))


def test_sem_caixa_em_python():
    assert "boundingRect" not in _ItemFigura.__dict__
    assert "boundingRect" in _ItemFiguraAbaixo.__dict__


def test_caixa_igual_a_de_antes_com_qualquer_caneta(app):
    cena = QGraphicsScene()
    for f in _figuras():
        item = item_da_figura(f)
        assert isinstance(item, _ItemFiguraAbaixo) == bool(f.contorno_abaixo)
        cena.addItem(item)
        for largura in (1.0, 2.6):                        # caneta do estilo e a da seleção
            caneta = QPen(Qt.GlobalColor.black, largura)
            caneta.setCosmetic(True)
            item.setPen(caneta)
            assert _quase(item.boundingRect(), _antiga(item)), (f.tipo, largura)
        # sem caneta: viga, laje e bordo «só arestas»; pilar no estado «formas» com o contorno oculto
        for sem in (QPen(Qt.PenStyle.NoPen), QPen(Qt.GlobalColor.black, 0.0)):
            item.setPen(sem)
            assert _quase(item.boundingRect(), _antiga(item)), f.tipo
        caixa = _antiga(item)                             # o caminho trocado por um menor, dentro: refaz a caixa
        novo = QPainterPath()
        novo.addRect(QRectF(caixa.left(), caixa.top(), caixa.width() / 2, caixa.height() / 2))
        item.setPen(QPen(Qt.GlobalColor.black, 1.0))
        item.setPath(novo)
        assert _quase(item.boundingRect(), _antiga(item)), f.tipo


@pytest.mark.parametrize("caneta", ["cosmetica", "sem"])
def test_clique_na_secao_de_baixo_do_pilar(app, caneta):
    """A parte da seção de baixo fora da de cima continua clicável (está na caixa e na forma), com ou sem caneta."""
    cena = QGraphicsScene()
    f = next(f for f in _figuras() if f.contorno_abaixo)
    item = item_da_figura(f)
    if caneta == "sem":
        item.setPen(QPen(Qt.PenStyle.NoPen))
    else:
        c = QPen(Qt.GlobalColor.black, 1.0)
        c.setCosmetic(True)
        item.setPen(c)
    cena.addItem(item)
    assert item in cena.items(QRectF(0.25, 0.5, 0.01, 0.01))


def test_caminho_maior_que_os_aneis(app):
    """Caminho trocado que sai dos anéis: a caixa é a união (como antes) e o clique segue só nos anéis."""
    cena = QGraphicsScene()
    f = next(f for f in _figuras() if f.tipo == "Cubeta")
    item = _ItemFigura(f)
    item.setPen(QPen(Qt.GlobalColor.black, 1.0))
    cena.addItem(item)
    c = QPainterPath()
    c.addRect(QRectF(-1.0, -2.0, 5.0, 3.0))
    item.setPath(c)
    assert _quase(item.boundingRect(), QRectF(-1.0, -2.0, 5.0, 3.0).united(QRectF(0.0, 0.0, 0.6, 0.6)))
    assert item.contains(item.mapFromScene(0.3, 0.3))
    assert not item.contains(item.mapFromScene(3.0, -1.5))
