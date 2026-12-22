"""VE.17: captura a grelha de um pavimento com o «Texto» em 11 e em 20 pt, para conferir que só os valores crescem e a
legenda de cores fica igual.

Uso: xvfb-run -a -s "-screen 0 1920x1080x24" python tools/bench/capturar_legenda_texto.py <obra.estr> <pasta> <rótulo>
(rodar na raiz do repositório). Grava <pasta>/<rótulo>-texto11.png e -texto20.png."""
import os
import sys
import time

sys.path.insert(0, os.getcwd())
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

aplicar_tema(app, "claro")
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.janelas import visualizador_esforcos as vz  # noqa: E402


def bombear(s=0.5):
    fim = time.time() + s
    while time.time() < fim:
        app.processEvents()
        time.sleep(0.01)


def main():
    projeto = arquivo.abrir(sys.argv[1])
    pasta, rotulo = sys.argv[2], sys.argv[3]
    os.makedirs(pasta, exist_ok=True)
    ed = projeto.edificios[0]
    grelha = next(c for _r, c in vz.va.modelos_do_edificio(ed) if c and "#" not in c)
    j = vz.VisualizadorEsforcos(projeto, ed, grelha, "My", em_segundo_plano=False)
    j.resize(1920, 1040)
    j.move(0, 0)
    j.show()
    bombear(3)
    for t in (11, 20):
        j.texto.setValue(t)
        bombear(1.5)
        app.primaryScreen().grabWindow(0, 0, 0, 1920, 1040).save(os.path.join(pasta, f"{rotulo}-texto{t}.png"))
    j.close()
    bombear(1)


if __name__ == "__main__":
    main()
