"""M1a (12/12/2026, modelador abaixo de 100 ms): imagem guardada da planta + camada transitória.

Oráculo: a própria planta pintada do zero. Depois de cada gesto (passar o mouse com brilho, selecionar, caixa de
seleção, contornos do Mover, comando, desfazer, zoom, pan, redimensionar, grade, troca de pavimento), o que está na
tela da janela (a imagem guardada com só a região alterada repintada, mais a camada por cima) tem de ser igual ao
quadro pintado inteiro na hora (`viewport().repaint()`), pixel a pixel. Uma diferença de até 8 níveis de cor é
aceita (a suavização de uma linha cortada na borda de uma região pode variar em 1 nível; o teste com a atualização
desligada mostra que pedaços velhos dão centenas de níveis).

E o ganho medido: mexer só na camada (caixa de seleção, contornos do Mover) não repinta a cena da planta.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"
TOLERANCIA_COR = 8


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _vista(qtbot, ed, pav_id):
    from estructo_ui.planta import VistaPlanta
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav_id)
    vista.enquadrar()
    _esperar(qtbot)
    return vista


def _esperar(qtbot, ms: int = 40) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    qtbot.wait(ms)
    QApplication.processEvents()


def _tela(vista) -> np.ndarray:
    """O que está na tela da janela, na área da planta (o que o Qt guardou, não um quadro novo)."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage
    vp = vista.canvas.viewport()
    canto = vp.mapTo(vista.window(), QPoint(0, 0))
    tela = vista.window().screen().grabWindow(vista.window().winId(), canto.x(), canto.y(), vp.width(), vp.height())
    imagem = tela.toImage().convertToFormat(QImage.Format.Format_RGB32)
    largura = imagem.width()
    dados = np.frombuffer(imagem.constBits(), np.uint8).reshape(imagem.height(), imagem.bytesPerLine())
    return dados[:, :largura * 4].reshape(imagem.height(), largura, 4).astype(int).copy()


def _conferir(qtbot, vista, passo: str) -> None:
    _esperar(qtbot)
    agora = _tela(vista)
    # o quadro inteiro pintado do zero, SEM a imagem guardada (repintar com ela ligada copiaria a
    # mesma imagem velha); a imagem e a região válida ficam como estavam para os passos seguintes
    assert vista.canvas.imagem_ligada, passo
    vista.canvas.imagem_ligada = False
    try:
        vista.canvas.viewport().repaint()
        _esperar(qtbot, 10)
        zero = _tela(vista)
    finally:
        vista.canvas.imagem_ligada = True
    assert agora.shape == zero.shape, passo
    diferenca = np.abs(agora - zero).max(axis=2)
    velhos = int((diferenca > TOLERANCIA_COR).sum())
    assert velhos == 0, f"{passo}: {velhos} pixels velhos"


def _ponto(vista, x: float, y: float):
    from PySide6.QtCore import QPoint, QPointF
    p = vista.canvas.mapFromScene(QPointF(x, y))
    return QPoint(round(p.x()), round(p.y()))


def _pavimento_cheio(ed):
    return max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))


def test_a_tela_fica_igual_ao_quadro_pintado_do_zero(qtbot, obra):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtTest import QTest
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    outro = next(p for p in ed.pavimentos if p.id != pav.id and p.vigas)
    vista = _vista(qtbot, ed, pav.id)
    vp = vista.canvas.viewport()
    assert vista.canvas.imagem_ligada, "a plataforma dos testes dá a tela em imagem"
    _conferir(qtbot, vista, "início")
    viga = pav.vigas[len(pav.vigas) // 2]
    (ax, ay), (bx, by) = viga.pontos[0], viga.pontos[-1]
    pilar = next(p for p in ed.pilares if p.id in vista.itens)
    # passar o mouse: o brilho de pré-seleção e o marcador do snap
    for i in range(25):
        QTest.mouseMove(vp, _ponto(vista, pilar.x - 1.5 + 0.12 * i, pilar.y - 0.4 + 0.03 * i))
    _conferir(qtbot, vista, "passar o mouse")
    QTest.mouseMove(vp, _ponto(vista, (ax + bx) / 2, (ay + by) / 2))
    _conferir(qtbot, vista, "brilho na viga")
    # seleção (canetas da cena e grips)
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, pilar.x, pilar.y))
    _conferir(qtbot, vista, "pilar selecionado")
    QTest.keyClick(vista.canvas, Qt.Key.Key_Escape)
    _conferir(qtbot, vista, "Esc")
    # caixa de seleção (camada) e o que ela pega (cena)
    xs = [p.x for p in ed.pilares]
    ys = [p.y for p in ed.pilares]
    x0, y0 = min(xs) - 1.0, min(ys) - 1.0
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0, y0))
    for i in range(12):
        QTest.mouseMove(vp, _ponto(vista, x0 + 0.8 * i, y0 + 0.6 * i))
    _conferir(qtbot, vista, "caixa no meio do arrasto")
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0 + 8.8, y0 + 6.6))
    _conferir(qtbot, vista, "caixa solta")
    QTest.keyClick(vista.canvas, Qt.Key.Key_Escape)
    # Mover: os contornos da seleção seguem o mouse (camada)
    vista.selecionar(frozenset(v.id for v in pav.vigas))
    QTest.mouseMove(vp, _ponto(vista, ax, ay))
    assert vista.iniciar_mover()
    for i in range(10):
        QTest.mouseMove(vp, _ponto(vista, ax + 0.3 * i, ay + 0.2 * i))
    _conferir(qtbot, vista, "contornos do Mover")
    vista.cancelar()
    vista.cancelar()
    _conferir(qtbot, vista, "Mover cancelado")
    # comando do modelo e desfazer (a cena muda em parte)
    h = cm.Historico(obra)
    vista.aplicar(_um_comando_aceito(h, cm, ed, [pilar.id, viga.id]))
    _conferir(qtbot, vista, "viga movida")
    vista.aplicar(h.desfazer())
    _conferir(qtbot, vista, "desfazer")
    # zoom, pan (a imagem anda junto; parado o arrasto, um quadro inteiro), redimensionar, grade
    vista.zoom_em(QPointF(vp.rect().center()), 2.5)
    _conferir(qtbot, vista, "zoom")
    for _ in range(5):
        vista.arrastar(29, -17)
        _esperar(qtbot, 5)
    qtbot.wait(400)
    _conferir(qtbot, vista, "pan")
    for i in range(10):
        QTest.mouseMove(vp, vp.rect().center() + _deslocamento(i))
    _conferir(qtbot, vista, "mouse depois do pan")
    vista.resize(900, 640)
    _conferir(qtbot, vista, "janela menor")
    vista.botao_grade.setChecked(False)
    _conferir(qtbot, vista, "sem grade")
    vista.botao_grade.setChecked(True)
    vista.definir_pavimento(outro.id)
    _conferir(qtbot, vista, "outro pavimento")
    vista.definir_pavimento(pav.id)
    _conferir(qtbot, vista, "de volta")


def _um_comando_aceito(h, cm, ed, ids):
    """Move o primeiro elemento que o crivo aceita (um pilar ou uma viga, poucos centímetros)."""
    for ident in ids:
        for dx, dy in ((0.05, 0.0), (0.0, 0.05), (-0.05, 0.0), (0.0, -0.05)):
            try:
                return h.executar(cm.mover(ed, [ident], dx, dy))
            except cm.ComandoRecusado:
                continue
    pytest.skip("nenhum movimento aceito no edifício-modelo")


def _deslocamento(i: int):
    from PySide6.QtCore import QPoint
    return QPoint(9 * i, 5 * i)


def test_mexer_so_na_camada_nao_repinta_a_cena(qtbot, obra):
    """O ganho do M1a: com a caixa de seleção e os contornos do Mover, os quadros só copiam a imagem guardada."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    vista = _vista(qtbot, ed, pav.id)
    vp = vista.canvas.viewport()
    q = vista.canvas.quadros
    xs = [p.x for p in ed.pilares]
    ys = [p.y for p in ed.pilares]
    x0, y0 = min(xs) - 1.0, min(ys) - 1.0
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0, y0))
    _esperar(qtbot)
    antes = dict(q)
    for i in range(1, 9):
        QTest.mouseMove(vp, _ponto(vista, x0 + 1.5 * i, y0 + 1.1 * i))
        _esperar(qtbot, 5)
    assert q["so_camada"] - antes["so_camada"] >= 6
    assert q["inteira"] == antes["inteira"] and q["parcial"] - antes["parcial"] <= 1
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0 + 12, y0 + 9))
    QTest.keyClick(vista.canvas, Qt.Key.Key_Escape)
    # o transitório não está na cena da planta (não vai ao DXF, à folha, ao Enquadrar nem ao clique)
    na_cena = set(vista.cena.items())
    for item in vista.itens_da_camada():
        assert item not in na_cena and item.scene() is vista.canvas.camada


def test_com_a_placa_de_video_a_imagem_guardada_fica_de_fora(qtbot, obra):
    """M1c (placa de vídeo): quem pinta a cena é a placa; a imagem guardada não entra e a camada vai por cima."""
    ed = obra.edificios[0]
    vista = _vista(qtbot, ed, _pavimento_cheio(ed).id)
    pintados = []

    class _Placa:
        def pintar(self, evento):
            pintados.append(evento.region().boundingRect())

    q = vista.canvas.quadros
    antes = dict(q)
    vista.canvas._pintor_placa = _Placa()
    try:
        vista.canvas.viewport().repaint()
        _esperar(qtbot, 10)
    finally:
        del vista.canvas._pintor_placa
    assert pintados
    assert q == antes                       # nenhum quadro pela imagem guardada
    assert vista.canvas.imagem_ligada        # e ela volta quando a placa sai


def test_a_imagem_guardada_com_dois_pixels_por_ponto(tmp_path):
    """Tela de alta densidade (DPI 200 %): a imagem guardada no tamanho em pixels do aparelho, sem pedaço velho."""
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    raiz = Path(__file__).resolve().parents[1]
    roteiro = tmp_path / "dpi.py"
    roteiro.write_text(_ROTEIRO_DPI, encoding="utf-8")
    ambiente = dict(os.environ, QT_SCALE_FACTOR="2", QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(raiz))
    saida = subprocess.run([sys.executable, str(roteiro), str(EXEMPLO)], cwd=raiz, env=ambiente,
                           capture_output=True, text=True, timeout=300)
    assert saida.returncode == 0, saida.stdout + saida.stderr
    assert "OK" in saida.stdout, saida.stdout + saida.stderr


_ROTEIRO_DPI = r'''
import sys
import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
app = QApplication([])
from estructo.modelo import arquivo
from estructo_ui.planta import VistaPlanta
projeto = arquivo.abrir(sys.argv[1])
ed = projeto.edificios[0]
pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
vista = VistaPlanta(None)
vista.resize(800, 600)
vista.show()
vista.carregar(ed, pav.id)
vista.enquadrar()
def esperar():
    for _ in range(5):
        app.processEvents()
def tela():
    vp = vista.canvas.viewport()
    canto = vp.mapTo(vista.window(), QPoint(0, 0))
    img = vista.window().screen().grabWindow(vista.window().winId(), canto.x(), canto.y(), vp.width(), vp.height())
    img = img.toImage().convertToFormat(QImage.Format.Format_RGB32)
    d = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
    return d[:, :img.width() * 4].astype(int).copy()
esperar()
vp = vista.canvas.viewport()
assert vp.devicePixelRatioF() == 2.0, vp.devicePixelRatioF()
assert vista.canvas.imagem_ligada
xs = [p.x for p in ed.pilares]; ys = [p.y for p in ed.pilares]
x0, y0 = min(xs) - 1.0, min(ys) - 1.0
def ponto(x, y):
    p = vista.canvas.mapFromScene(QPointF(x, y)); return QPoint(round(p.x()), round(p.y()))
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, ponto(x0, y0))
for i in range(10):
    QTest.mouseMove(vp, ponto(x0 + 1.2 * i, y0 + 0.9 * i)); app.processEvents()
for i in range(10, 3, -1):
    QTest.mouseMove(vp, ponto(x0 + 1.2 * i, y0 + 0.9 * i)); app.processEvents()
esperar()
agora = tela()
assert vista.canvas._imagem.devicePixelRatioF() == 2.0
assert vista.canvas._imagem.width() == vp.width() * 2
vp.repaint(); esperar()
zero = tela()
velhos = int((np.abs(agora - zero) > 8).sum())
assert velhos == 0, velhos
print("OK")
'''
