"""Calcular da calculadora de bloco, A/B alternado no mesmo processo (frente JA, JA.16, 20/12/2026): A = o 3D desenha
na hora mesmo escondido (como antes do JA.16), B = o código atual. Mede o `calcular()` e mais o tempo ocupado da
linha da tela nos 500 ms seguintes (o visualizador novo aparece e o 3D pinta: o quadro do VTK sai no paintEvent),
P50, janela real no xvfb.

Uso: xvfb-run -a -s "-screen 0 1920x1080x24" python medir_calcular_bloco.py <raiz> [n=11]"""
import os, sys, time  # noqa: E401
RAIZ = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 11
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
from PySide6.QtCore import QEvent, QEventLoop
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo_ui.blocos import vista3d_bloco
from estructo_ui.blocos.calculadora import CalculadoraBloco


def bombear(ms):
    fim = time.perf_counter() + ms / 1000
    while time.perf_counter() < fim:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        time.sleep(0.002)


def desenhar_sempre(self):                       # o desenhar de antes do JA.16
    if vista3d_bloco._ADIADAS is not None:
        if not any(v is self for v in vista3d_bloco._ADIADAS):
            vista3d_bloco._ADIADAS.append(self)
        return
    self.janela.Render()


if __name__ == "__main__":
    atual = vista3d_bloco.Vista3DBloco.desenhar
    c = CalculadoraBloco(); c.resize(1600, 900); c.show(); bombear(1500)
    tempos = {"A": [], "B": []}
    for i in range(N + 1):
        for k in (("A", "B") if i % 2 else ("B", "A")):
            vista3d_bloco.Vista3DBloco.desenhar = desenhar_sempre if k == "A" else atual
            t = time.perf_counter(); c.calcular(); dt = (time.perf_counter() - t) * 1000
            fim = time.perf_counter() + 0.5
            while time.perf_counter() < fim:         # soma o que a linha da tela fica ocupada depois
                t = time.perf_counter(); app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
                app.sendPostedEvents(None, QEvent.Type.DeferredDelete); dt += (time.perf_counter() - t) * 1000
                time.sleep(0.002)
            if i:
                tempos[k].append(dt)
    med = lambda v: sorted(v)[len(v) // 2]
    for k, nome in (("A", "3D desenha escondido"), ("B", "atual")):
        print(f"{k} {nome}: Calcular + ocupado depois P50 {med(tempos[k]):.0f} ms ({[round(x) for x in tempos[k]]})")
    os._exit(0)
