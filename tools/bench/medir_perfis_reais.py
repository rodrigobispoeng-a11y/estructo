"""MET.33: o galpão metálico da MET.20e no 3D, com os perfis na geometria real: tempo de abrir, girar e refazer depois de uma mudança, e as imagens.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1700x950x24" python tools/bench/medir_perfis_reais.py <pasta de saída> [porticos=4] [raiz do programa]
A raiz (outra cópia do repositório) mede a versão de antes com o mesmo galpão. Na nuvem o OpenGL é por software: vale a comparação."""
import os
import statistics
import sys
import time

if __name__ == "__main__":
    raiz = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    saida = os.path.abspath(sys.argv[1])
    os.makedirs(saida, exist_ok=True)
    sys.path[:0] = [raiz, os.path.join(raiz, "tools", "bench")]
    os.chdir(raiz)
    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication
    formato = QSurfaceFormat.defaultFormat()
    formato.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(formato)
    app = QApplication([])
    import tests.test_macros_metalicas_met20d as base
    if len(sys.argv) > 2:
        base._galpao.__defaults__ = (int(sys.argv[2]),)
    from capturar_met20e import galpao

    from estructo_ui.vista3d.widget import Vista3D
    _p, e = galpao()
    vista = Vista3D()
    vista.resize(1600, 850)
    vista.show()

    def medir(fazer) -> float:
        t = time.perf_counter()
        fazer()
        vista.desenhar_agora()
        vista.janela.WaitForCompletion()
        return 1000 * (time.perf_counter() - t)

    abrir = medir(lambda: vista.carregar(e))
    app.processEvents()
    camera = vista.renderer.ren.GetActiveCamera()

    def girar() -> None:
        camera.Azimuth(4)
        vista.renderer.ren.ResetCameraClippingRange()

    def mudar() -> None:
        e.pilares[0].y += 0.01
        vista.carregar(e)
    giros, mudancas = [medir(girar) for _ in range(45)][5:], [medir(mudar) for _ in range(12)][2:]
    print(f"{len(e.pilares)} pilares, {len(e.barras_metalicas)} barras: abrir {abrir:.0f} ms; girar {statistics.median(giros):.1f} (pior {max(giros):.1f}); "
          f"refazer com um pilar mudado {statistics.median(mudancas):.1f} (pior {max(mudancas):.1f})", flush=True)
    for nome, foco, olho in (("no", (0.1, 0.0, 5.9), (1.1, -1.5, 5.3)), ("terca", (4.0, 5.0, 6.6), (5.3, 3.6, 7.5)), ("geral", (6.0, 7.5, 3.0), (30.0, -22.0, 17.0))):
        camera.SetFocalPoint(*foco)
        camera.SetPosition(*olho)
        camera.SetViewUp(0, 0, 1)
        vista.renderer.ren.ResetCameraClippingRange()
        for _ in range(5):
            app.processEvents()
        vista.desenhar_agora()
        vista.screen().grabWindow(vista.winId()).save(os.path.join(saida, f"met-33-3d-{nome}.png"))
    os._exit(0)
