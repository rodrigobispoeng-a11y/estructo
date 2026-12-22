"""VE.21 (22/12/2026): A/B no mesmo processo, alternando troca a troca, das cores dos diagramas em bytes (o ramo) ×
em float64 (antes do VE.21, `cores_tqs` com `em_bytes` desligado): CPU da troca de combinação e da troca mais o 1º
quadro (`desenhar_agora`, onde o VTK convertia as cores em float para bytes). Modelo resolvido guardado (LER=<arq.pk>
de `medir_visualizador_esforcos.py`). N= trocas (padrão 40).
Uso: LER=<arq.pk> xvfb-run -a python ab_cores_bytes_ve21.py <raiz> <obra.estr> <pavimento>"""
import os, sys, pickle, time
RAIZ, ARQ, PAV = sys.argv[1:4]
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1"); os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication
app = QApplication([])
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo.analitico import vista as va
from estructo.analitico import visualizador_esforcos as ve
from estructo.modelo import arquivo
from estructo_ui.janelas import visualizador_esforcos as vz
projeto = arquivo.abrir(ARQ); ed = projeto.edificios[0]
coleta_lixo.congelar_projetos(); coleta_lixo.congelar_projeto(projeto)
guardados = pickle.load(open(os.environ["LER"], "rb"))
chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1]
             and next(p for p in ed.pavimentos if p.id == va.chave_da_grelha(c)[0]).nome == PAV)
j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", resolver=lambda *_a: guardados[_a[2]], em_segundo_plano=False)
j.show(); app.processEvents()
if os.environ.get("PEQUENA"): j.vista.resize(64, 48); app.processEvents()
j.vista.desenhar_agora()
orig = ve.cores_tqs
def em_float(*a, em_bytes=False, **k): return orig(*a, **k)
n = j.combinacao.count(); idx = [(1 + k * 5) % n for k in range(int(os.environ.get("N", "40")))]
for i in idx[:3]: j.combinacao.setCurrentIndex(i)
res = {"bytes": [], "float": [], "bytes+desenho": [], "float+desenho": []}
for r, i in enumerate(idx):
    modo = "bytes" if r % 2 == 0 else "float"
    ve.cores_tqs = orig if modo == "bytes" else em_float
    t = time.process_time(); j.combinacao.setCurrentIndex(i); t1 = time.process_time()
    j.vista.desenhar_agora(); t2 = time.process_time()
    res[modo].append((t1 - t) * 1000); res[modo + "+desenho"].append((t2 - t) * 1000)
    app.processEvents()
for k, v in res.items():
    v.sort(); print(k, "P50", round(v[len(v)//2], 1), "min", round(v[0], 1))
os._exit(0)
