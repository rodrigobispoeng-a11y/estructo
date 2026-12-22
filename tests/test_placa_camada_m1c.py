"""M1c + M1a (13/12/2026): a planta pela placa de vídeo pinta também a camada transitória (`canvas.camada`).

Oráculo, pixel a pixel, com a placa LIGADA, depois de cada gesto da camada (caixa de seleção no meio do arrasto,
contornos do Mover, marcador do snap e leitura ao passar o mouse):

1. fora da região da camada (caixa dos itens da camada na tela, com folga), o quadro é igual ao da mesma planta
   pintada pela placa SEM a camada: a camada não suja nem deixa velha a planta;
2. dentro dela há pixels diferentes: a camada aparece por cima (antes da integração ela sumia com a placa ligada);
3. terminado o gesto (Esc), o quadro é igual ao de uma montagem inteira nova da cena na placa, sem resto da camada.
   (Não ao quadro de antes do gesto: a caixa de seleção muda a fase do tracejado das cubetas também sem a placa.)

O quadro «sem a camada» é pintado pelo mesmo caminho da placa, com a pintura da camada desligada só naquele quadro.
Uma diferença de até 8 níveis de cor é aceita (a mesma tolerância do teste da M1a).

A placa precisa de uma janela de verdade com OpenGL (no Qt «offscreen» dos testes o QOpenGLWidget não tem contexto):
os testes rodam num processo filho com o Qt «xcb» num X virtual (xvfb, OpenGL em software do Mesa), pelo
`test_em_janela_real`; no processo dos testes, com o «offscreen», os demais ficam de fora (rodam no filho).

Também: a camada vai por cima quando o Qt pinta a cena no lugar da placa (montando, mudança grande, erro da placa),
e mexer só na camada não refaz nada da cena na placa (o ganho: um quadro inteiro da placa, sem repintar a planta).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"
TOLERANCIA_COR = 8
FOLGA_PX = 4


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


def _janela_com_opengl() -> bool:
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.platformName() not in ("offscreen", "minimal")


def test_em_janela_real():
    """Roda os testes deste arquivo num processo filho com janela de verdade (xvfb + Qt «xcb»)."""
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.instance() is not None and _janela_com_opengl():
        pytest.skip("já numa janela com OpenGL: os testes rodam aqui mesmo")
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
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
    assert saida.stdout.count("PASSED tests") == 3 and "SKIPPED" not in saida.stdout, fim


def _vista(qtbot, monkeypatch, ed, pav_id):
    from estructo_ui.desenho2d import placa
    if not _janela_com_opengl():
        pytest.skip("roda no processo filho com janela de verdade (test_em_janela_real)")
    if not placa.disponivel():
        pytest.skip("sem OpenGL 3.3 nesta máquina")
    monkeypatch.setenv("ESTRUCTO_PLANTA_PLACA", "1")
    from estructo_ui.planta import VistaPlanta
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    # no Windows o QTest.mouseMove move o cursor de verdade: com outra janela por cima, a planta recebe o leaveEvent,
    # perde o ponto do cursor e não desenha os contornos do Mover (medido no notebook, 13/12/2026)
    vista.raise_()
    vista.activateWindow()
    qtbot.waitActive(vista)
    vista.carregar(ed, pav_id)
    vista.enquadrar()
    pintor = vista.canvas._pintor_placa
    assert pintor is not None
    for _ in range(400):                          # a placa monta a cena em fatias no tempo ocioso
        _esperar(qtbot, 5)
        if pintor.cena_placa is not None and pintor.cena_placa.pronta:
            break
    vista.canvas.viewport().repaint()
    _esperar(qtbot)
    assert pintor.cena_placa.pronta and pintor.falhou is None, pintor.falhou
    return vista


def _tela(vista) -> np.ndarray:
    """O que está na tela da janela, na área da planta (o grab do QOpenGLWidget repintaria pelo paintGL)."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage
    vp = vista.canvas.viewport()
    canto = vp.mapTo(vista.window(), QPoint(0, 0))
    tela = vista.window().screen().grabWindow(vista.window().winId(), canto.x(), canto.y(), vp.width(), vp.height())
    imagem = tela.toImage().convertToFormat(QImage.Format.Format_RGB32)
    largura = imagem.width()
    dados = np.frombuffer(imagem.constBits(), np.uint8).reshape(imagem.height(), imagem.bytesPerLine())
    return dados[:, :largura * 4].reshape(imagem.height(), largura, 4).astype(int).copy()


def _quadro(qtbot, vista) -> np.ndarray:
    vista.canvas.viewport().repaint()
    _esperar(qtbot, 10)
    return _tela(vista)


def _sem_camada(qtbot, vista, monkeypatch) -> np.ndarray:
    """O mesmo quadro da placa, com a pintura da camada desligada só nele."""
    canvas = vista.canvas
    with monkeypatch.context() as m:
        m.setattr(canvas, "_pintar_camada", lambda pintor, regiao: None)
        return _quadro(qtbot, vista)


def _mascara_da_camada(vista, forma) -> np.ndarray:
    """Pixels cobertos pelos itens visíveis da camada (caixa na tela, com folga)."""
    camada = vista.canvas.camada
    dentro = np.zeros(forma[:2], bool)
    for item in camada.items():
        if item.parentItem() is not None or not item.isVisible():
            continue
        r = camada.retangulo_na_tela(item)
        if r.isEmpty():
            continue
        x0, y0 = max(r.left() - FOLGA_PX, 0), max(r.top() - FOLGA_PX, 0)
        x1, y1 = min(r.right() + FOLGA_PX + 1, forma[1]), min(r.bottom() + FOLGA_PX + 1, forma[0])
        dentro[y0:y1, x0:x1] = True
    return dentro


def _diferentes(a, b) -> np.ndarray:
    return np.abs(a - b).max(axis=2) > TOLERANCIA_COR


def _conferir(qtbot, vista, monkeypatch, passo: str) -> None:
    _esperar(qtbot)
    com = _tela(vista)
    sem = _sem_camada(qtbot, vista, monkeypatch)
    _quadro(qtbot, vista)                         # volta à tela com a camada para os passos seguintes
    dentro = _mascara_da_camada(vista, com.shape)
    assert dentro.any(), f"{passo}: nenhum item da camada à vista"
    dif = _diferentes(com, sem)
    fora = int((dif & ~dentro).sum())
    assert fora == 0, f"{passo}: {fora} pixels da planta mudaram fora da camada"
    assert int((dif & dentro).sum()) > 20, f"{passo}: a camada não aparece por cima da placa"


def _ponto(vista, x: float, y: float):
    from PySide6.QtCore import QPoint, QPointF
    p = vista.canvas.mapFromScene(QPointF(x, y))
    return QPoint(round(p.x()), round(p.y()))


def _pavimento_cheio(ed):
    return max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))


def test_a_placa_pinta_a_camada_por_cima_sem_sujar_a_planta(qtbot, monkeypatch, obra):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    vista = _vista(qtbot, monkeypatch, ed, pav.id)
    vp = vista.canvas.viewport()
    # caixa de seleção no meio do arrasto
    xs = [p.x for p in ed.pilares]
    ys = [p.y for p in ed.pilares]
    x0, y0 = min(xs) - 1.0, min(ys) - 1.0
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0, y0))
    for i in range(10):
        QTest.mouseMove(vp, _ponto(vista, x0 + 0.8 * i, y0 + 0.6 * i))
    _conferir(qtbot, vista, monkeypatch, "caixa no meio do arrasto")
    QTest.keyClick(vista.canvas, Qt.Key.Key_Escape)
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0, y0))
    QTest.keyClick(vista.canvas, Qt.Key.Key_Escape)
    vista.cancelar()
    _esperar(qtbot)
    vista.selecionar(frozenset())
    # contornos do Mover
    viga = pav.vigas[len(pav.vigas) // 2]
    (ax, ay) = viga.pontos[0]
    vista.selecionar(frozenset(v.id for v in pav.vigas))
    QTest.mouseMove(vp, _ponto(vista, ax, ay))
    assert vista.iniciar_mover()
    for i in range(8):
        QTest.mouseMove(vp, _ponto(vista, ax + 0.3 * i, ay + 0.2 * i))
    _conferir(qtbot, vista, monkeypatch, "contornos do Mover")
    vista.cancelar()
    vista.cancelar()
    vista.selecionar(frozenset())
    # terminado o gesto, nada da camada sobra na planta (o marcador e a leitura seguem o mouse: escondidos; o
    # brilho de pré-seleção é da cena da planta e some quando o mouse sai)
    for item in (vista.marcador, vista.leitura):
        item.setVisible(False)
    vista.apagar_brilho()
    _esperar(qtbot)
    depois = _quadro(qtbot, vista)
    pintor = vista.canvas._pintor_placa
    pintor.cena_placa.soltar()
    pintor.cena_placa = None                      # a cena montada de novo, inteira
    for _ in range(400):
        _esperar(qtbot, 5)
        if pintor.cena_placa is not None and pintor.cena_placa.pronta:
            break
    nova = _quadro(qtbot, vista)
    velhos = int(_diferentes(depois, nova).sum())
    assert velhos == 0, f"{velhos} pixels sobraram do gesto"


def test_a_camada_vai_por_cima_quando_o_qt_pinta_a_cena(qtbot, monkeypatch, obra):
    """Montando a cena (troca de pavimento) ou com a placa com erro, o Qt pinta a cena e a camada vai por cima."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    vista = _vista(qtbot, monkeypatch, ed, pav.id)
    vp = vista.canvas.viewport()
    pintor = vista.canvas._pintor_placa
    xs = [p.x for p in ed.pilares]
    ys = [p.y for p in ed.pilares]
    x0, y0 = min(xs) - 1.0, min(ys) - 1.0
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0, y0))
    for i in range(10):
        QTest.mouseMove(vp, _ponto(vista, x0 + 0.8 * i, y0 + 0.6 * i))
    pintor.falhou = "teste: placa com erro"            # daí em diante o Qt desenha a cena
    _conferir(qtbot, vista, monkeypatch, "Qt pinta a cena")
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0 + 8, y0 + 6))


def test_mexer_so_na_camada_nao_refaz_a_cena_na_placa(qtbot, monkeypatch, obra):
    """O ganho da integração: a caixa de seleção crescendo só redesenha o quadro da placa (matriz e buffer iguais);
    nenhum item da planta é relido."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from estructo_ui.desenho2d import placa
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    vista = _vista(qtbot, monkeypatch, ed, pav.id)
    vp = vista.canvas.viewport()
    pintor = vista.canvas._pintor_placa
    cp = pintor.cena_placa
    lidos = []
    original = placa.pt.ler_item
    monkeypatch.setattr(placa.pt, "ler_item", lambda *a, **k: (lidos.append(1), original(*a, **k))[1])
    versao = cp.versao
    quadros = dict(vista.canvas.quadros)
    xs = [p.x for p in ed.pilares]
    ys = [p.y for p in ed.pilares]
    x0, y0 = min(xs) - 1.0, min(ys) - 1.0
    QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0, y0))
    _esperar(qtbot)
    medidas = []
    for i in range(1, 9):
        QTest.mouseMove(vp, _ponto(vista, x0 + 1.5 * i, y0 + 1.1 * i))
        _esperar(qtbot, 5)
        medidas.append(dict(pintor.medidas))
    QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, _ponto(vista, x0, y0))
    assert pintor.cena_placa is cp and cp.pronta
    assert not lidos, f"{len(lidos)} itens da planta relidos ao mexer só na camada"
    assert all("camada_ms" in m for m in medidas), "a placa pintou todos os quadros, com a camada"
    assert vista.canvas.quadros == quadros, "a imagem guardada da M1a fica fora do caminho da placa"
    assert cp.versao == versao and all(m["bytes_enviados"] == 0 for m in medidas), "o buffer da cena foi reenviado"
