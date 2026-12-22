"""IU.F131 (16/12/2026): pixels da planta com as cubetas pintadas juntas por laje. Em cada pavimento: o resumo (sha1)
dos pixels da planta enquadrada (e de dois pedaços dela), de dois zooms e da planta com parte das cubetas e lajes selecionadas e depois sem
seleção; quantas lajes ficaram juntas; e a CPU da repintura inteira (fora da tela). Rodar na main e no ramo e comparar
os resumos (`ESTRUCTO_CUBETAS_JUNTAS` não existe: a main é a referência). Uso:
cubetas_juntas.py <raiz> <obra.estr> <saida.json> [pavimento]"""
import gc
import hashlib
import json
import os
import statistics
import sys
import time

RAIZ, ARQ, SAIDA = sys.argv[1:4]
FILTRO = sys.argv[4] if len(sys.argv) > 4 else ""
sys.path.insert(0, RAIZ)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF, QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.planta import VistaPlanta  # noqa: E402

projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
vista = VistaPlanta(None)
vista.resize(1600, 900)
vista.show()
saida = {}


def imagem() -> QImage:
    cv = vista.canvas
    vp = cv.viewport()
    img = QImage(vp.size(), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.white)
    p = QPainter(img)
    p.setRenderHints(cv.renderHints())
    t = time.thread_time()
    cv.render(p, QRectF(vp.rect()), vp.rect())
    imagem.ms = (time.thread_time() - t) * 1000
    p.end()
    return img


def resumo() -> str:
    """A tela inteira e dois pedaços (o item da laje pinta só os blocos de cubetas expostos)."""
    img = imagem()                  # a imagem viva enquanto os bytes são copiados
    h = hashlib.sha1(bytes(img.constBits()))
    cv = vista.canvas
    r = cv.viewport().rect()
    for alvo in (QRect(r.width() // 3, r.height() // 3, 160, 90), QRect(r.width() // 2, r.height() // 5, 37, 23)):
        pedaco = QImage(alvo.size(), QImage.Format.Format_ARGB32_Premultiplied)
        pedaco.fill(Qt.GlobalColor.white)
        p = QPainter(pedaco)
        p.setRenderHints(cv.renderHints())
        cv.render(p, QRectF(pedaco.rect()), alvo)
        p.end()
        h.update(bytes(pedaco.constBits()))
    return h.hexdigest()


def cpu(n: int = 12) -> float:
    for _ in range(3):
        imagem()
    ts = []
    for _ in range(n):
        imagem()
        ts.append(imagem.ms)
    return statistics.median(ts)


def juntas() -> int:
    est = getattr(vista.cena, "cubetas", None)
    return len(est.grupos) if est is not None else -1


gc.disable()
for pav in ed.pavimentos:
    if FILTRO and FILTRO.upper() not in pav.nome.upper():
        continue
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    app.processEvents()
    h = [resumo()]
    ms = cpu()
    centro = QPointF(vista.canvas.viewport().rect().center())
    vista.zoom_em(centro, 4.0)
    app.processEvents()
    h.append(resumo())
    vista.zoom_em(centro, 0.1)
    app.processEvents()
    h.append(resumo())
    vista.enquadrar()
    app.processEvents()
    ids = sorted(i for i in vista.itens if "#cubeta:" in i or "#justaposta:" in i)[::7]
    ids += sorted(i for i in vista.itens if i.startswith("L"))[:5]
    if hasattr(vista, "selecionar"):
        vista.selecionar(ids)
        app.processEvents()
    h.append(resumo())
    if hasattr(vista, "selecionar"):
        vista.selecionar([])
        app.processEvents()
    h.append(resumo())
    saida[pav.nome] = h
    print(f"{pav.nome:18s} {' '.join(x[:8] for x in h)}  juntas {juntas():4d}  CPU {ms:5.1f} ms", flush=True)
json.dump(saida, open(SAIDA, "w"), indent=1, ensure_ascii=False)
os._exit(0)
