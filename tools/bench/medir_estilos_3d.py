"""Estilos de exibição do 3D (25/12/2026): tempo de trocar o estilo (tecla → quadro na tela) e de girar em cada um.

xvfb-run -a -s "-screen 0 1700x950x24" python tools/bench/medir_estilos_3d.py [projeto.estr] [giros=40]
Na nuvem o OpenGL é por software: vale a comparação com o «opaco», que é o desenho de antes. Meta no notebook: 50 ms."""
from __future__ import annotations

import os
import statistics
import sys
import time

if __name__ == "__main__":
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [raiz]
    projeto = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(raiz, "exemplos", "Edificio-exemplo-completo.estr")
    giros = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    os.chdir(raiz)
    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import QApplication
    formato = QSurfaceFormat.defaultFormat()
    formato.setSwapInterval(0)
    QSurfaceFormat.setDefaultFormat(formato)
    app = QApplication.instance() or QApplication([])
    from estructo.estilo3d import EXIBICOES
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.widget import Vista3D
    vista = Vista3D()
    vista.resize(1600, 850)
    vista.show()
    vista.carregar(arquivo.abrir(projeto).edificios[0])
    app.processEvents()
    camera = vista.renderer.ren.GetActiveCamera()

    def quadro(fazer) -> float:
        t = time.perf_counter()
        fazer()
        vista.desenhar_agora()
        vista.janela.WaitForCompletion()
        return 1000 * (time.perf_counter() - t)

    def girar() -> None:
        camera.Azimuth(4)
        vista.renderer.ren.ResetCameraClippingRange()

    def resumo(tempos) -> str:
        return f"{statistics.median(tempos):7.1f} {max(tempos):7.1f}"

    for _ in range(5):
        quadro(girar)
    print(f"{os.path.basename(projeto)}: {len(vista.renderer.lotes)} lotes; ms, mediana e pior")
    print(f"{'estilo':14s} {'trocar':>15s} {'girar':>15s}")
    chaves = list(EXIBICOES)
    for k, chave in enumerate(chaves):
        trocas = []
        for _ in range(6):
            vista.definir_exibicao(chaves[k - 1])
            vista.desenhar_agora()
            trocas.append(quadro(lambda c=chave: vista.definir_exibicao(c)))
        print(f"{chave:14s} {resumo(trocas)} {resumo([quadro(girar) for _ in range(giros)])}", flush=True)
    os._exit(0)
