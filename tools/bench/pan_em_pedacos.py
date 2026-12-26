"""IU.F132: o pan com as faixas pintadas uma por vez dá os mesmos pixels que a região inteira de uma vez, numa obra.
Para cada pavimento: enquadra, zoom ×2,5 e 6 passos de pan; a tela é comparada pixel a pixel nas duas maneiras.
Uso (janela real): QT_QPA_PLATFORM=xcb xvfb-run -a python tools/bench/pan_em_pedacos.py <raiz> <obra.estr> [pav,pav]"""
import sys, os
RAIZ, ARQ = sys.argv[1:3]
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage
app = QApplication.instance() or QApplication([])
from estructo.modelo import arquivo
from estructo_ui.planta import VistaPlanta
from estructo_ui.desenho2d import imagem_guardada as ig
ig.REFRESCO_PAN_MS = 600_000
obra = arquivo.abrir(ARQ); ed = obra.edificios[0]
nomes = sys.argv[3].split(",") if len(sys.argv) > 3 else None
def esperar(n=30):
    for _ in range(n):
        app.processEvents()
def tela(v):
    vp = v.canvas.viewport(); t, dx, dy, _ = ig.ImagemGuardada._tela_da_janela(vp)
    im = t.copy(dx, dy, vp.width(), vp.height()).convertToFormat(QImage.Format.Format_RGB32)
    return np.frombuffer(im.constBits(), np.uint8).reshape(im.height(), im.bytesPerLine()).copy()
def telas(pav, em_pedacos):
    ig.PINTAR_EM_PEDACOS = em_pedacos
    v = VistaPlanta(None); v.resize(1600, 900); v.show(); v.carregar(ed, pav.id); v.enquadrar(); esperar()
    v.zoom_em(QPointF(v.canvas.viewport().rect().center()), 2.5); esperar()
    r = []
    for dx, dy in ((29, -17), (-13, 23), (31, 0), (0, -19), (-7, -5), (17, 11)):
        v.arrastar(dx, dy); esperar(5); r.append(tela(v))
    v.close(); v.deleteLater(); esperar(5)
    return r
ruins = 0
for pav in ed.pavimentos:
    if nomes and pav.nome not in nomes or not (pav.vigas or pav.lajes):
        continue
    a, b = telas(pav, False), telas(pav, True)
    difs = [int((x != y).sum()) for x, y in zip(a, b)]
    ruins += sum(1 for d in difs if d)
    print(f"{pav.nome:24s} bytes diferentes por passo: {difs}", flush=True)
print("IGUAL" if ruins == 0 else f"DIFERENTE em {ruins} passos")
