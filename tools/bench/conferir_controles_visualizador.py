"""Controles do visualizador de esforços (relato do Eng. Rodrigo, 19/12/2026: «a transparência parou de funcionar, bem
como o controle do tamanho dos diagramas»): abre o pórtico e uma grelha a partir do pickle do
`medir_visualizador_esforcos.py` (GUARDAR=), mexe no Zoom em cada grandeza e na Transparência do Modelo 3D e conta os
pixels que mudaram no quadro (vtkWindowToImageFilter; o `grab()` do widget não pega o OpenGL) e os erros nos slots.

Uso: xvfb-run -a -s "-screen 0 1600x1000x24" python conferir_controles_visualizador.py <obra.estr> <modelos.pk>
(rodar na raiz do repositório)"""
import sys, os, pickle, time, traceback
RAIZ = os.getcwd(); sys.path.insert(0, RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1"); os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication
app = QApplication([])
from estructo_ui.tema.qt import aplicar_tema; aplicar_tema(app, "claro")
from estructo_ui import coleta_lixo, prioridade_tela
coleta_lixo.instalar(app); prioridade_tela.instalar()
erros = []
sys.excepthook = lambda t, v, tb: erros.append("".join(traceback.format_exception(t, v, tb))[-600:])
from estructo.modelo import arquivo
from estructo_ui.janelas import visualizador_esforcos as vz
from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
from vtkmodules.util.numpy_support import vtk_to_numpy
projeto = arquivo.abrir(sys.argv[1]); ed = projeto.edificios[0]
with open(sys.argv[2], "rb") as f: g = pickle.load(f)
def bomb(s=0.3):
    fim = time.time() + s
    while time.time() < fim: app.processEvents(); time.sleep(0.01)
for chave in list(g)[:2]:
    j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", resolver=lambda _p, _e, c: g[c], em_segundo_plano=False)
    j.resize(1400, 900); j.show(); bomb(2)
    def img():
        bomb(0.3)
        f = vtkWindowToImageFilter(); f.SetInput(j.vista.renderer.janela); f.ReadFrontBufferOff(); f.Update()
        return vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()).copy()
    dif = lambda a, b: int((a != b).any(axis=1).sum())
    for gr in [j.resultado.itemData(i) for i in range(j.resultado.count())][:6]:
        j.resultado.setCurrentIndex(j.resultado.findData(gr)); bomb(0.5)
        a = img(); j.zoom.setValue(250); b = img(); j.zoom.setValue(100); c = img()
        print(repr(chave[:4]), gr, "zoom ida", dif(a, b), "volta", dif(b, c), "volta=orig", dif(a, c), "erros", len(erros), flush=True)
    j.acao_solido.setChecked(True); bomb(15)
    for v in (50, 80, 95, 96, 98, 60):
        a = img(); j.transparencia.setValue(v); b = img(); print(repr(chave[:4]), "transp modelo", v, dif(a, b), "erros", len(erros), flush=True)
    j.close(); bomb(1)
print("\n".join(erros[:3]))
