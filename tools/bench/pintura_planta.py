"""IU.F128 (16/12/2026): CPU da pintura da planta de uma obra real, sem a janela do programa nem o laço da tela: a vista
da planta (`VistaPlanta`, fora da tela) pinta a cena inteira e um pedaço numa imagem, `n` vezes; mediana e mínimo do
tempo de CPU da linha (`time.thread_time`). Serve para A/B de mudanças na pintura dos itens (rodar na main e no ramo,
alternado). Uso: pintura_planta.py <raiz> <obra.estr> <pavimento> [n]"""
import os
import statistics
import sys
import time

RAIZ, ARQ, PAV = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 30
sys.path.insert(0, RAIZ)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.planta import VistaPlanta  # noqa: E402

projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
pav = next(p for p in ed.pavimentos if PAV.upper() in p.nome.upper())
vista = VistaPlanta(None)
vista.resize(1600, 900)
vista.show()
vista.carregar(ed, pav.id)
vista.enquadrar()
app.processEvents()
cv = vista.canvas
vp = cv.viewport()
imagem = QImage(vp.size(), QImage.Format.Format_ARGB32_Premultiplied)


def pintar(alvo: QRect) -> float:
    imagem.fill(Qt.GlobalColor.white)
    p = QPainter(imagem)
    p.setRenderHints(cv.renderHints())
    t = time.thread_time()
    cv.render(p, QRectF(alvo), alvo)
    d = (time.thread_time() - t) * 1000
    p.end()
    return d


import gc  # noqa: E402
gc.disable()
r = vp.rect()
pedaco = QRect(r.width() // 4, r.height() // 4, r.width() // 2, r.height() // 2)
for nome, alvo in (("tela inteira", r), ("meio da tela", pedaco)):
    for _ in range(3):
        pintar(alvo)
    ts = [pintar(alvo) for _ in range(N)]
    print(f"{nome:14s} CPU mediana {statistics.median(ts):6.1f} ms  mínimo {min(ts):6.1f} ms  (n={N})", flush=True)
os._exit(0)
