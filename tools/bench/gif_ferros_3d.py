"""GIF de «Ferros em 3D»: a câmera chega à alça do painel π, dá a volta nela e vai ao conector da mesa (PRE.23d).

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/gif_ferros_3d.py <arquivo.gif>
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "xcb" if os.environ.get("DISPLAY") else "offscreen")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PIL import Image  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aplicacoes import painel_pi_desenho as ppd  # noqa: E402
from estructo.colisao import colocacao as co  # noqa: E402
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402
from estructo_ui.vista3d.armaduras import JanelaArmaduras3D  # noqa: E402
from tests import test_laje_pi_edificio_pre23 as tp  # noqa: E402

# (centro, distância m, azimute e altura em graus, quadros até a próxima)
PASSOS = (((4.0, 1.25, 0.3), 13.0, -125.0, 35.0, 14), ((1.6, 0.625, 0.45), 3.2, -120.0, 25.0, 22), ((1.6, 0.625, 0.45), 3.2, -40.0, 20.0, 14),
          ((0.45, 0.1, 0.58), 1.5, -100.0, 40.0, 14), ((0.45, 0.1, 0.58), 1.5, -60.0, 45.0, 1))
LARGURA = 720                            # px do GIF


def _quadros():
    for (c0, d0, a0, h0, n), (c1, d1, a1, h1, _n) in zip(PASSOS, PASSOS[1:]):
        for k in range(n):
            t = (1 - math.cos(math.pi * k / n)) / 2
            yield tuple(p + t * (q - p) for p, q in zip(c0, c1)), d0 * (d1 / d0) ** t, a0 + t * (a1 - a0), h0 + t * (h1 - h0)
    yield PASSOS[-1][:4]


def main(destino: Path) -> None:
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    _p, e, _pav = tp.com_paineis()
    c = co.do_documento(next(d for d in ppd.documentos(e) if d.nome == "LP2"))
    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="LP2", contatos=c.contatos, pecas=c.pecas)
    j.resize(1500, 950)
    j.show()
    QTest.qWait(1200)
    cam, imagens = j.vista.renderer.ren.GetActiveCamera(), []
    for centro, dist, az, alt in _quadros():
        a, h = math.radians(az), math.radians(alt)
        cam.SetFocalPoint(*centro)
        cam.SetPosition(centro[0] + dist * math.cos(h) * math.cos(a), centro[1] + dist * math.cos(h) * math.sin(a), centro[2] + dist * math.sin(h))
        cam.SetViewUp(0.0, 0.0, 1.0)
        j.vista.renderer.ren.ResetCameraClippingRange()
        j.vista.desenhar()
        QTest.qWait(60)
        q = app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        im = Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1)
        im = im.crop((397, 30, im.width, im.height))                    # só a vista, sem o painel da esquerda
        imagens.append(im.resize((LARGURA, round(im.height * LARGURA / im.width))))
    paleta = imagens[len(imagens) // 2].quantize(48)
    imagens = [i.quantize(palette=paleta, dither=Image.Dither.NONE) for i in imagens]
    imagens[0].save(destino, save_all=True, append_images=imagens[1:], duration=[110] * (len(imagens) - 1) + [1800], loop=0)
    os._exit(0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
