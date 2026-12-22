"""13/12/2026, depois do IU.F84 (Eng. Rodrigo no notebook: «o brilho de seleção não funciona», «o Mover não deixa o
elemento preso ao cursor», «a caixa de seleção só aparece no primeiro quadrante a partir da origem»). Com a planta pela
placa de vídeo:

1. O `QOpenGLWidget` que a placa põe como vista do canvas nascia sem rastrear o mouse: o movimento sem botão não chegava
   à planta (pré-seleção, Mover flutuante, marcador do snap). Os testes da placa mandavam o movimento pelo QTest, que
   entrega o evento mesmo sem rastreio. Oráculo: a vista da placa rastreia o mouse como a vista do Qt.
2. A camada transitória (caixa de seleção, contornos do Mover) era pintada com a transformação da cena ainda no pintor;
   o recorte em pixels virava o retângulo (0, 0)–(largura, altura) em metros da cena. Oráculo: com a origem no meio da
   tela, a caixa arrastada para cada um dos quatro lados muda os pixels da tela como a caixa sem a placa (mesma conta
   de pixels, a menos de 3 %: o Qt arredonda a borda da caixa meio pixel diferente).

Roda num processo filho com janela de verdade (xvfb + Qt «xcb»), como `test_placa_camada_m1c`.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

TOLERANCIA_COR = 8


def _janela_com_opengl() -> bool:
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.platformName() not in ("offscreen", "minimal")


def test_em_janela_real():
    """Roda os testes deste arquivo num processo filho com janela de verdade (xvfb + Qt «xcb»)."""
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.instance() is not None and _janela_com_opengl():
        pytest.skip("já numa janela com OpenGL: os testes rodam aqui mesmo")
    if not sys.platform.startswith("linux") or shutil.which("xvfb-run") is None:
        pytest.skip("sem X virtual (xvfb-run) nesta máquina")
    raiz = Path(__file__).resolve().parents[1]
    ambiente = dict(os.environ, QT_QPA_PLATFORM="xcb", PYTHONPATH=str(raiz))
    ambiente.pop("CI_PARTE", None)            # a parte da suíte deste job tiraria os testes do filho (conftest)
    saida = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1600x1000x24", sys.executable, "-m", "pytest", "-q",
                            "-rA", "-p", "no:cacheprovider", "-p", "no:randomly", str(Path(__file__)), "-k",
                            "not test_em_janela_real"], cwd=raiz, env=ambiente, capture_output=True, text=True,
                           timeout=600)
    fim = saida.stdout[-3000:] + saida.stderr[-3000:]
    assert saida.returncode == 0, fim
    assert saida.stdout.count("PASSED tests") == 2 and "SKIPPED" not in saida.stdout, fim


def _esperar(qtbot, ms: int = 40) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    qtbot.wait(ms)
    QApplication.processEvents()


def _tela(janela, vista) -> np.ndarray:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage
    vp = vista.canvas.viewport()
    canto = vp.mapTo(janela, QPoint(0, 0))
    tela = janela.screen().grabWindow(janela.winId(), canto.x(), canto.y(), vp.width(), vp.height())
    imagem = tela.toImage().convertToFormat(QImage.Format.Format_RGB32)
    largura = imagem.width()
    dados = np.frombuffer(imagem.constBits(), np.uint8).reshape(imagem.height(), imagem.bytesPerLine())
    return dados[:, :largura * 4].reshape(imagem.height(), largura, 4)[:, :, :3].astype(int).copy()


def _quadro_pronto(qtbot, janela, vista) -> np.ndarray:
    pintor = vista.canvas._pintor_placa
    for _ in range(400):                          # a placa monta a cena nova em fatias no tempo ocioso
        _esperar(qtbot, 5)
        cp = pintor.cena_placa
        if cp is not None and cp.pronta and cp.cena is vista.canvas.scene():
            break
    vista.canvas.viewport().repaint()
    _esperar(qtbot)
    assert pintor.falhou is None, pintor.falhou
    assert pintor.cena_placa.pronta and pintor.cena_placa.cena is vista.canvas.scene()
    return _tela(janela, vista)


def _diferentes(a: np.ndarray, b: np.ndarray) -> int:
    return int((np.abs(a - b).max(axis=2) > TOLERANCIA_COR).sum())


def _vista(qtbot, monkeypatch, placa_ligada: bool):
    from estructo_ui.desenho2d import placa
    if not _janela_com_opengl():
        pytest.skip("roda no processo filho com janela de verdade (test_em_janela_real)")
    if not placa.disponivel():
        pytest.skip("sem OpenGL 3.3 nesta máquina")
    monkeypatch.setenv("ESTRUCTO_PLANTA_PLACA", "1" if placa_ligada else "0")
    from estructo_ui.planta import VistaPlanta
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1000, 700)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, max(ed.pavimentos, key=lambda p: p.cota).id)
    vista.enquadrar()
    assert (getattr(vista.canvas, "_pintor_placa", None) is not None) == placa_ligada
    if placa_ligada:
        _quadro_pronto(qtbot, vista.window(), vista)
    return vista


def test_vista_da_placa_rastreia_o_mouse(qtbot, monkeypatch):
    qt = _vista(qtbot, monkeypatch, False)
    com_placa = _vista(qtbot, monkeypatch, True)
    assert qt.canvas.viewport().hasMouseTracking()
    assert com_placa.canvas.viewport().hasMouseTracking()


def _caixas_em_volta_da_origem(qtbot, vista) -> list[int]:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    vp = vista.canvas.viewport()
    vista.canvas.centerOn(0.0, 0.0)
    _esperar(qtbot, 200)
    centro = QPoint(vp.width() // 2, vp.height() // 2)
    contas = []
    for dx, dy in ((150, 100), (-150, 100), (150, -100), (-150, -100)):
        vp.repaint()
        _esperar(qtbot, 100)
        antes = _tela(vista.window(), vista)
        QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centro)
        for i in range(1, 11):
            QTest.mouseMove(vp, centro + QPoint(dx * i // 10, dy * i // 10))
            _esperar(qtbot, 10)
        vp.repaint()
        _esperar(qtbot, 100)
        contas.append(_diferentes(_tela(vista.window(), vista), antes))
        QTest.keyClick(vista.canvas, Qt.Key.Key_Escape)
        QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centro + QPoint(dx, dy))
        vista.cancelar()
        vista.selecionar(frozenset())
        _esperar(qtbot, 100)
    return contas


def test_caixa_de_selecao_nos_quatro_lados_da_origem(qtbot, monkeypatch):
    referencia = _caixas_em_volta_da_origem(qtbot, _vista(qtbot, monkeypatch, False))
    contas = _caixas_em_volta_da_origem(qtbot, _vista(qtbot, monkeypatch, True))
    assert min(referencia) > 1000, referencia
    for com, sem in zip(contas, referencia):
        assert abs(com - sem) <= 0.03 * sem, (contas, referencia)
