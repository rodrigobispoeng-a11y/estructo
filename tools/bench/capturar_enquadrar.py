"""«Enquadrar» da vista 3D com peça esbelta em pé e com vista estreita.

xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturar_enquadrar.py <pasta de saída> <sufixo>

Um pilar de 40 × 40 com 12 m, de frente; e uma viga de 12 m numa vista mais alta que larga."""
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def main(saida: Path, sufixo: str) -> None:
    sys.path.insert(0, str(RAIZ))
    saida.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.cena3d import Camera
    from estructo.geometria.solidos import Prisma
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    aplicar_tema(app)
    pecas = {"pilar": (Prisma("a", "P1", "Pilar", "pav", 1, ((0, 0), (0.4, 0), (0.4, 0.4), (0, 0.4)), z0=0.0, z1=12.0),
                       (900, 640), (0.25, -1.0, 0.15)),
             "viga": (Prisma("b", "V1", "Viga", "pav", 1, ((0, 0), (12, 0), (12, 0.2), (0, 0.2)), z0=2.4, z1=3.0),
                      (460, 640), (0.1, -1.0, 0.3))}
    for nome, (prisma, tamanho, direcao) in pecas.items():
        vista = Vista3D(fundo_escuro=False)
        vista.resize(*tamanho)
        vista.show()
        vista.cena.por_elemento[prisma.elemento_id] = [prisma]
        vista.renderer.adicionar(prisma)
        angulo = vista.renderer.camera().campo_visao
        vista.cena.camera = Camera((0, 0, 0), direcao, campo_visao=angulo)
        vista.renderer.definir_camera(vista.cena.camera)
        vista.enquadrar()
        fim = time.perf_counter() + 1.0
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"{nome}-{sufixo}.png"))
        vista.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
    sys.stdout.flush()
    os._exit(0)                                  # a janela do VTK derruba o encerramento do Python no Xvfb
