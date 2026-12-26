"""MET.9i: capturas do transpasse da terça no 3D: o galpão e a emenda sobre a tesoura, de perto.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 2600x1700x24" python tools/bench/capturar_met9i.py <pasta de saída>"""
import os
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tools.bench.capturar_met9g import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    _p, e, macro = galpao(cj.COM_TRANSPASSE)
    vista = Vista3D(fundo_escuro=False)
    vista.resize(2400, 1500)
    vista.show()
    vista.renderer.malhas_em_segundo_plano = False
    vista.carregar(e)
    vista.enquadrar()
    terca = next(b for b in e.barras_metalicas if b.id == macro.barras[sorted(macro.barras)[2]])
    apoio = tuple(a + (b - a) / 3 for a, b in zip(terca.inicio, terca.fim))

    def foto(nome, distancia, direcao):
        olho = tuple(a - d * distancia for a, d in zip(apoio, direcao))
        cam = vista.renderer.ren.GetActiveCamera()
        cam.SetFocalPoint(*apoio)
        cam.SetPosition(*olho)
        cam.SetViewUp(0, 0, 1)
        vista.renderer.ren.ResetCameraClippingRange()
        fim = time.perf_counter() + 2.0
        while time.perf_counter() < fim:
            vista.renderer.ren.GetRenderWindow().Render()
            app.processEvents()
            time.sleep(0.05)
        app.primaryScreen().grabWindow(vista.winId()).save(os.path.join(saida, f"met-9i-{nome}.png"))
    foto("galpao", 26.0, (0.55, 0.65, -0.5))
    foto("transpasse", 3.2, (0.75, 0.45, -0.5))
    sys.stdout.flush()
    os._exit(0)
