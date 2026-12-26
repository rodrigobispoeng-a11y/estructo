"""IU.F132 (19/12/2026): a região a refazer pintada retângulo por retângulo (as faixas do pan).

O `QGraphicsView` junta os itens da caixa que envolve a região pedida; as duas faixas que o pan descobre (em L) pediam
os itens da tela inteira. Pintar cada faixa sozinha dá os mesmos pixels: cada pixel é pintado pelos mesmos itens, na
mesma ordem, com o recorte do retângulo dele.

Oráculo: a mesma sequência de pans pintada com a região inteira de uma vez (como antes, `PINTAR_EM_PEDACOS = False`)
e em pedaços; a tela tem de ser igual pixel a pixel (sem tolerância), antes do quadro inteiro do refresco do pan.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def test_pedacos_so_quando_os_retangulos_ficam_bem_menores_que_a_caixa():
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QRegion
    from estructo_ui.desenho2d import imagem_guardada as ig
    # faixas do pan: uma vertical (17 px) e uma horizontal (11 px) numa tela de 800 × 600
    faixas = QRegion(QRect(0, 0, 17, 600)) + QRegion(QRect(17, 589, 783, 11))
    pedacos = ig._pedacos_da_pintura(faixas)
    assert len(pedacos) == 2
    assert sum((p.boundingRect().width() * p.boundingRect().height()) for p in pedacos) == 17 * 600 + 783 * 11
    # um retângulo só, ou retângulos que enchem a caixa: de uma vez, como antes
    assert ig._pedacos_da_pintura(QRegion(QRect(0, 0, 800, 600))) == [QRegion(QRect(0, 0, 800, 600))]
    cheia = QRegion(QRect(0, 0, 400, 600)) + QRegion(QRect(400, 0, 400, 500))
    assert len(ig._pedacos_da_pintura(cheia)) == 1
    # muitos pedaços pequenos (uma mudança espalhada): de uma vez
    muitos = QRegion()
    for i in range(ig.MAX_PEDACOS + 1):
        muitos += QRegion(QRect(100 * i, 50 * i, 5, 5))
    assert len(ig._pedacos_da_pintura(muitos)) == 1


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _telas_do_pan(qtbot, ed, pav_id, em_pedacos: bool, monkeypatch) -> list[np.ndarray]:
    from PySide6.QtCore import QPointF
    from estructo_ui.desenho2d import imagem_guardada as ig
    from estructo_ui.planta import VistaPlanta
    from tests.test_imagem_guardada_m1a import _esperar, _tela
    monkeypatch.setattr(ig, "PINTAR_EM_PEDACOS", em_pedacos)
    monkeypatch.setattr(ig, "REFRESCO_PAN_MS", 60_000)      # o quadro inteiro do refresco não vem no meio
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav_id)
    vista.enquadrar()
    _esperar(qtbot)
    vista.zoom_em(QPointF(vista.canvas.viewport().rect().center()), 2.5)
    _esperar(qtbot)
    vezes = []
    original = ig.ImagemGuardada._pintar_em_pedacos
    monkeypatch.setattr(ig.ImagemGuardada, "_pintar_em_pedacos",
                        lambda self, pedacos, regiao: (vezes.append(len(pedacos)), original(self, pedacos, regiao)))
    telas = []
    for dx, dy in ((29, -17), (-13, 23), (31, 0), (0, -19), (-7, -5)):
        vista.arrastar(dx, dy)
        _esperar(qtbot, 5)
        telas.append(_tela(vista))
    vista.close()
    assert bool(vezes) == em_pedacos, "o pan pintou as faixas uma por vez"
    return telas


def test_o_pan_em_pedacos_da_os_mesmos_pixels(qtbot, obra, monkeypatch):
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    de_uma_vez = _telas_do_pan(qtbot, ed, pav.id, False, monkeypatch)
    em_pedacos = _telas_do_pan(qtbot, ed, pav.id, True, monkeypatch)
    for k, (a, b) in enumerate(zip(de_uma_vez, em_pedacos)):
        assert a.shape == b.shape
        assert int((a != b).any(axis=2).sum()) == 0, f"pan {k}: pixels diferentes"


def test_cada_pedaco_so_pinta_dentro_dele(qtbot, obra):
    """O `QGraphicsView` não recorta à região do evento: sem o recorte do sistema por pedaço, os itens do 1º pedaço
    vazam para o 2º (e são pintados de novo por cima dele, somando a suavização)."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QRegion
    from estructo_ui.desenho2d import imagem_guardada as ig
    from tests.test_imagem_guardada_m1a import _esperar, _vista
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
    vista = _vista(qtbot, ed, pav.id)
    vp = vista.canvas.viewport()
    largura, altura = vp.width(), vp.height()
    a = QRect(0, 0, 40, altura)                       # as faixas de um pan: vertical à esquerda, horizontal embaixo
    b = QRect(40, altura - 30, largura - 40, 30)
    fotos = []
    original = ig.ImagemGuardada._pintar_em_pedacos

    def so_o_primeiro(self, pedacos, regiao):
        original(self, pedacos[:1], regiao)
        tela, dx, dy, _ = ig.ImagemGuardada._tela_da_janela(vp)
        img = tela.copy(dx + b.x(), dy + b.y(), b.width(), b.height()).convertToFormat(QImage.Format.Format_RGB32)
        fotos.append(np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine()).copy())
        original(self, pedacos[1:], regiao)

    ig.ImagemGuardada._pintar_em_pedacos = so_o_primeiro
    try:
        vista.canvas._cena_mudou = True
        vp.repaint(QRegion(a) + QRegion(b))
        _esperar(qtbot)
    finally:
        ig.ImagemGuardada._pintar_em_pedacos = original
    assert fotos, "a região em L foi pintada em pedaços"
    faixa = fotos[0][:, :b.width() * 4].reshape(-1, 4)
    # a faixa b, antes do pedaço dela, só tem o fundo liso do viewport (nenhum traço do pedaço a)
    assert len(np.unique(faixa, axis=0)) == 1
    vista.close()


@pytest.mark.parametrize("escala", ["1.25", "1.5", "2"])
def test_o_pan_em_pedacos_com_a_tela_ampliada(tmp_path, escala):
    """IU.F166: com a escala da tela acima de 100 %, o recorte por pedaço ia multiplicado duas vezes pela escala: a faixa
    descoberta pelo pan ficava em branco até o próximo redesenho. Mesmo oráculo: a região inteira pintada de uma vez."""
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    raiz = Path(__file__).resolve().parents[1]
    roteiro = tmp_path / "escala.py"
    roteiro.write_text(_ROTEIRO_ESCALA, encoding="utf-8")
    ambiente = dict(os.environ, QT_SCALE_FACTOR=escala, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(raiz))
    saida = subprocess.run([sys.executable, str(roteiro), str(EXEMPLO), escala], cwd=raiz, env=ambiente,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert saida.returncode == 0 and "OK" in saida.stdout, saida.stdout + saida.stderr


_ROTEIRO_ESCALA = r'''
import sys
import numpy as np
from PySide6.QtCore import QPointF, QRect
from PySide6.QtGui import QImage, QRegion
from PySide6.QtWidgets import QApplication
app = QApplication([])
from estructo.modelo import arquivo
from estructo_ui.desenho2d import imagem_guardada as ig
from estructo_ui.planta import VistaPlanta
ig.REFRESCO_PAN_MS = 60_000      # o quadro inteiro do refresco nao vem no meio
ed = arquivo.abrir(sys.argv[1]).edificios[0]
pav = max(ed.pavimentos, key=lambda p: len(p.vigas) + len(p.lajes))
vezes = []
original = ig.ImagemGuardada._pintar_em_pedacos
def contado(self, pedacos, regiao):
    vezes.append(len(pedacos))
    original(self, pedacos, regiao)
ig.ImagemGuardada._pintar_em_pedacos = contado

def esperar():
    for _ in range(5):
        app.processEvents()

def telas(em_pedacos):
    ig.PINTAR_EM_PEDACOS = em_pedacos
    vezes.clear()
    vista = VistaPlanta(None)
    vista.resize(800, 600)
    vista.show()
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    esperar()
    vp = vista.canvas.viewport()
    assert abs(vp.devicePixelRatioF() - float(sys.argv[2])) < 1e-9, vp.devicePixelRatioF()
    vista.zoom_em(QPointF(vp.rect().center()), 2.5)
    esperar()
    fotos = []
    def fotografar():
        esperar()
        assert vista.canvas.imagem_ligada
        img = vista.canvas._imagem.convertToFormat(QImage.Format.Format_RGB32)
        d = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
        fotos.append(d[:, :img.width() * 4].reshape(img.height(), img.width(), 4).copy())
    # o arrasto (em 200 % a imagem anda junto e sobram as faixas; em 125 % e 150 % um passo que nao da pixel inteiro do
    # aparelho pinta a tela toda)
    for dx, dy in ((28, -16), (-12, 24), (32, 0), (0, -20), (-8, -4)):
        vista.arrastar(dx, dy)
        fotografar()
    # uma mudanca da cena em L, com cantos em ponto impar (fracao de pixel do aparelho em 125 % e 150 %)
    largura, altura = vp.width(), vp.height()
    for e in (41, 131):
        vista.canvas._cena_mudou = True
        vp.repaint(QRegion(QRect(0, 0, e, altura)) + QRegion(QRect(e, altura - e, largura - e, e)))
        fotografar()
    assert bool(vezes) == em_pedacos, vezes
    vista.close()
    return fotos

for k, (a, b) in enumerate(zip(telas(False), telas(True))):
    diferentes = int((a != b).any(axis=2).sum())
    assert diferentes == 0, f"quadro {k}: {diferentes} pixels diferentes"
print("OK")
'''
