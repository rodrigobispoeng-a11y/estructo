"""IU.F135 (19/12/2026, zoom a 60 FPS com a planta toda à vista; protótipo desligado até o ok visual): com a roda
girando, cada quadro é a imagem guardada levada ao zoom novo; parada a roda, a cena é repintada inteira.

Oráculos:
- durante a roda, a cena não é repintada (contador de quadros) e o quadro na tela fica no lugar certo: comparado com a
  planta pintada do zero no mesmo zoom, a diferença média é bem menor que a do mesmo quadro deslocado 6 px (o ponto
  sob o mouse fica parado, como no zoom de sempre);
- parada a roda, a tela fica igual à planta pintada do zero (até 8 níveis de cor, a regra do M1a);
- desligado, nenhum quadro pela imagem.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _esperar(qtbot, ms: int = 40) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    qtbot.wait(ms)
    QApplication.processEvents()


def _vista(qtbot, ed):
    from estructo_ui.planta import VistaPlanta
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1000, 700)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    _esperar(qtbot, 200)
    return vista


def _tela(vista) -> np.ndarray:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage
    vp = vista.canvas.viewport()
    canto = vp.mapTo(vista.window(), QPoint(0, 0))
    tela = vista.window().screen().grabWindow(vista.window().winId(), canto.x(), canto.y(), vp.width(), vp.height())
    imagem = tela.toImage().convertToFormat(QImage.Format.Format_RGB32)
    largura = imagem.width()
    dados = np.frombuffer(imagem.constBits(), np.uint8).reshape(imagem.height(), imagem.bytesPerLine())
    return dados[:, :largura * 4].reshape(imagem.height(), largura, 4)[:, :, :3].astype(int).copy()


def _do_zero(qtbot, vista) -> np.ndarray:
    vista.canvas.imagem_ligada = False
    try:
        vista.canvas.viewport().repaint()
        _esperar(qtbot, 10)
        return _tela(vista)
    finally:
        vista.canvas.imagem_ligada = True


def _dente(vista, sentido: int, onde) -> None:
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    vp = vista.canvas.viewport()
    QApplication.sendEvent(vp, QWheelEvent(onde, QPointF(vp.mapToGlobal(onde.toPoint())), QPoint(0, 0),
                                           QPoint(0, 120 * sentido), Qt.MouseButton.NoButton,
                                           Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))


@pytest.mark.parametrize("sentido", [1, -1])
def test_roda_girando_pela_imagem_e_nitida_quando_para(qtbot, obra, monkeypatch, sentido):
    from PySide6.QtCore import QPointF
    from estructo_ui.desenho2d import imagem_guardada as ig
    monkeypatch.setattr(ig, "ZOOM_PELA_IMAGEM", True)
    vista = _vista(qtbot, obra.edificios[0])
    cv = vista.canvas
    assert cv.imagem_ligada
    vp = cv.viewport()
    onde = QPointF(vp.width() * 0.4, vp.height() * 0.55)
    inteiras = cv.quadros["inteira"]
    for _ in range(2):
        _dente(vista, sentido, onde)
        cv.viewport().repaint()
    assert cv.quadros["pela_imagem"] >= 2
    assert cv.quadros["inteira"] == inteiras             # a cena não foi repintada com a roda girando
    girando = _tela(vista)
    nitida = _do_zero(qtbot, vista)                       # a cena no zoom de agora, pintada do zero
    deslocada = np.roll(girando, 6, axis=1)
    certa, errada = np.abs(girando - nitida).mean(), np.abs(deslocada - nitida).mean()
    assert certa < 0.6 * errada, (certa, errada)
    # a roda para: a repintura nítida, igual à pintada do zero
    _esperar(qtbot, ig.ZOOM_PELA_IMAGEM_MS + 120)
    assert cv.quadros["inteira"] > inteiras
    parada = _tela(vista)
    assert int((np.abs(parada - _do_zero(qtbot, vista)).max(axis=2) > 8).sum()) == 0


def test_desligado_sem_quadro_pela_imagem(qtbot, obra, monkeypatch):
    from PySide6.QtCore import QPointF
    from estructo_ui.desenho2d import imagem_guardada as ig
    monkeypatch.setattr(ig, "ZOOM_PELA_IMAGEM", False)
    vista = _vista(qtbot, obra.edificios[0])
    vp = vista.canvas.viewport()
    for _ in range(3):
        _dente(vista, 1, QPointF(vp.width() / 2, vp.height() / 2))
        vp.repaint()
    assert vista.canvas.quadros["pela_imagem"] == 0
