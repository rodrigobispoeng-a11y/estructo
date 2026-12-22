"""VE.21 (22/12/2026): o quadro do visualizador de esforços igual, pixel a pixel, entre dois códigos. Abre o pórtico e as
grelhas guardados por `medir_visualizador_esforcos.py` (GUARDAR=<arq.pk>), passa por grandezas, combinações (casos e
envoltórias), transparências do diagrama e escalas de cor, e grava cada quadro (vtkWindowToImageFilter; o `grab()` do
widget não pega o OpenGL) em PNG na pasta de saída. Rodar uma vez com a main (worktree) e outra com o ramo; depois
`--comparar A B` conta os pixels diferentes.
  xvfb-run -a -s "-screen 0 1600x1000x24" python igual_quadro_visualizador.py <raiz> <obra.estr> <modelos.pk> <saida/>
  python igual_quadro_visualizador.py --comparar <saidaA/> <saidaB/>"""
import os
import sys

if sys.argv[1] == "--comparar":
    import numpy as np
    from PIL import Image
    a, b = sys.argv[2:4]
    ruins = n = 0
    for nome in sorted(os.listdir(a)):
        x = np.asarray(Image.open(os.path.join(a, nome)))
        y = np.asarray(Image.open(os.path.join(b, nome)))
        n += 1
        d = int((x != y).any(axis=-1).sum()) if x.shape == y.shape else -1
        if d:
            ruins += 1
            print(nome, "pixels diferentes:", d)
    print(f"{n} quadros;", "IGUAL" if ruins == 0 else f"DIFERENTE em {ruins}")
    sys.exit(0)

import pickle
import time

RAIZ, ARQ, PK, SAIDA = sys.argv[1:5]
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
os.makedirs(SAIDA, exist_ok=True)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

aplicar_tema(app, "claro")
from PIL import Image  # noqa: E402
from vtkmodules.util.numpy_support import vtk_to_numpy  # noqa: E402
from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter  # noqa: E402

from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.janelas import visualizador_esforcos as vz  # noqa: E402

projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
with open(PK, "rb") as f:
    g = pickle.load(f)


def bomb(s=0.2):
    fim = time.time() + s
    while time.time() < fim:
        app.processEvents()
        time.sleep(0.01)


for n_m, chave in enumerate(g):
    j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", resolver=lambda _p, _e, c: g[c], em_segundo_plano=False)
    j.resize(1400, 900)
    j.show()
    bomb(1.5)

    def gravar(nome):
        j.vista.desenhar_agora()
        bomb(0.1)
        f = vtkWindowToImageFilter()
        f.SetInput(j.vista.renderer.janela)
        f.ReadFrontBufferOff()
        f.Update()
        im = f.GetOutput()
        w, h, _ = im.GetDimensions()
        px = vtk_to_numpy(im.GetPointData().GetScalars()).reshape(h, w, -1)[::-1]
        Image.fromarray(px).save(os.path.join(SAIDA, f"m{n_m}-{nome}.png"), compress_level=1)

    n_c = j.combinacao.count()
    combos = sorted({0, 1, n_c // 2, n_c - 1})
    grandezas = [j.resultado.itemData(i) for i in range(j.resultado.count())]
    for gr in grandezas[:5]:
        j.resultado.setCurrentIndex(j.resultado.findData(gr))
        bomb(0.2)
        for ic in combos:
            j.combinacao.setCurrentIndex(ic)
            bomb(0.1)
            gravar(f"{gr}-c{ic}")
        if gr != "D":
            for t in (0, 60, 90):
                j.transparencia_diagrama.setValue(t)
                gravar(f"{gr}-transp{t}")
            j.transparencia_diagrama.setValue(round(100 * (1 - vz.OPACIDADE_DIAGRAMA)))
    print(chave[:4] if isinstance(chave, tuple) else chave, "ok", flush=True)
    j.close()
    bomb(0.5)
os._exit(0)
