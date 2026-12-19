"""Laço de pintura da planta toda à vista (o pior quadro do zoom, IU.F134), para o perfil em C++ e o A/B:
cada volta muda a escala um pouco (a roda nunca repete a escala) e pinta a vista sem a imagem guardada.
  QT_QPA_PLATFORM=xcb xvfb-run -a python tools/bench/pintura_toda_laco.py <raiz> <obra.estr> <pav> [segundos]
  py-spy record --native -r 400 -o perfil.txt -f raw -- <o mesmo comando>
Imprime P50 e P10 da pintura (ms)."""
import sys, os, time, gc
RAIZ, ARQ, PAV = sys.argv[1:4]
SEG = float(sys.argv[4]) if len(sys.argv) > 4 else 15
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo.modelo import arquivo
from estructo_ui.planta import VistaPlanta
obra = arquivo.abrir(ARQ); ed = obra.edificios[0]
pav = next(p for p in ed.pavimentos if PAV.upper() in p.nome.upper())
v = VistaPlanta(None); v.resize(1600, 900); v.show()
for _ in range(30):
    app.processEvents()
v.carregar(ed, pav.id); v.enquadrar()
for _ in range(60):
    app.processEvents()
vp = v.canvas.viewport(); c = QPointF(vp.rect().center()); v.canvas.imagem_ligada = False
gc.disable(); ts = []; k = 0; fim = time.perf_counter() + SEG
while time.perf_counter() < fim:
    k += 1; v.enquadrar(); v.zoom_em(c, 1.0 + 0.001 * (k % 97)); app.processEvents()
    t = time.perf_counter(); vp.repaint(); ts.append((time.perf_counter() - t) * 1000)
ts.sort()
print(f"{pav.nome}: {len(ts)} pinturas; P50 {ts[len(ts) // 2]:.1f} ms, P10 {ts[len(ts) // 10]:.1f} ms", flush=True)
# GRUPOS=1: quanto cada grupo de itens (classe, marca, caneta cosmética ou larga, preenchido) custa na pintura toda:
# a pintura com o grupo escondido, mediana de 15 (ganho = custo do grupo)
if os.environ.get("GRUPOS") == "1":
    import collections
    from PySide6.QtWidgets import QAbstractGraphicsShapeItem
    def chave(it):
        k = type(it).__name__ + "/" + str(it.data(1))
        if isinstance(it, QAbstractGraphicsShapeItem):
            p = it.pen(); k += f" pen{'C' if p.isCosmetic() else 'L'}{p.widthF():.2g}" + (" cheio" if it.brush().style() != 0 else "")
        return k
    caixa = v.canvas.mapToScene(vp.rect()).boundingRect()
    grupos = collections.defaultdict(list)
    for it in v.canvas.scene().items(caixa):
        if it.isVisible():
            grupos[chave(it)].append(it)
    def med():         # CPU da linha (thread_time), 10º menor de 30: o relógio da nuvem oscila mais que um grupo
        ts = []
        for _ in range(30):
            c = time.thread_time(); vp.repaint(); ts.append((time.thread_time() - c) * 1000)
        return sorted(ts)[9]
    base = med(); res = []
    for k, its in grupos.items():
        for it in its: it.setVisible(False)
        app.processEvents(); sem = med()
        for it in its: it.setVisible(True)
        app.processEvents(); com = med()      # a base de novo, junto (A/B alternado)
        res.append((round(com - sem, 1), k, len(its)))
    res.sort(reverse=True)
    print(f"base {base:.1f} ms")
    for r in res[:25]: print("  ", r)
