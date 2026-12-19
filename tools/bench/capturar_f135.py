"""IU.F135 (zoom pela imagem guardada com a roda girando): capturas lado a lado do quadro durante a roda (imagem
ampliada ou reduzida) e do quadro nítido depois que ela para, aproximando e afastando, na janela real (xvfb).
  ESTRUCTO_ZOOM_PELA_IMAGEM=1 QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1920x1080x24" \\
      python tools/bench/capturar_f135.py <raiz> <obra.estr> <pav> <saida.png>"""
import sys, os, time
RAIZ, ARQ, PAV, SAIDA = sys.argv[1:5]
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF, QPoint, Qt, QRect
from PySide6.QtGui import QWheelEvent, QImage, QPainter, QFont, QColor
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo.modelo import arquivo
from estructo_ui.planta import VistaPlanta
obra = arquivo.abrir(ARQ); ed = obra.edificios[0]
pav = next(p for p in ed.pavimentos if PAV.upper() in p.nome.upper())
v = VistaPlanta(None); v.resize(1200, 700); v.move(0, 0); v.show()
def esperar(ms):
    fim = time.perf_counter() + ms / 1000
    while time.perf_counter() < fim:
        app.processEvents(); time.sleep(0.005)
esperar(300); v.carregar(ed, pav.id); v.enquadrar(); esperar(800)
vp = v.canvas.viewport()
def dente(sentido, onde):
    g = QPointF(vp.mapToGlobal(onde.toPoint()))
    app.sendEvent(vp, QWheelEvent(onde, g, QPoint(0, 0), QPoint(0, 120 * sentido), Qt.MouseButton.NoButton,
                                  Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
def foto():
    app.processEvents()
    tela = app.primaryScreen().grabWindow(0).toImage()
    canto = vp.mapToGlobal(QPoint(0, 0))
    return tela.copy(QRect(canto, vp.size()))
fotos = []
onde = QPointF(vp.width() * 0.42, vp.height() * 0.55)
for sentido, rot in ((1, "aproximando"), (-1, "afastando")):
    for _ in range(3):
        dente(sentido, onde); esperar(30)
    fotos.append((f"roda girando, {rot} (3 dentes)", foto()))
    esperar(400)
    fotos.append(("roda parada: nítida", foto()))
w, h = vp.width(), vp.height()
saida = QImage(2 * w + 10, 2 * (h + 30), QImage.Format.Format_RGB32); saida.fill(QColor("#808080"))
p = QPainter(saida); f = QFont(); f.setPointSize(13); f.setBold(True); p.setFont(f)
for k, (rot, img) in enumerate(fotos):
    x, y = (k % 2) * (w + 10), (k // 2) * (h + 30)
    p.fillRect(x, y, w, 30, QColor("#202D29")); p.setPen(QColor("white")); p.drawText(x + 8, y + 21, rot)
    p.drawImage(x, y + 30, img)
p.end(); saida.save(SAIDA); print("ok", SAIDA, v.canvas.quadros)
