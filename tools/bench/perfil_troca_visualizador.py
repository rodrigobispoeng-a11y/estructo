"""VE.16 (20/12/2026): perfil (cProfile) da troca de combinação no visualizador de esforços, com o modelo resolvido
guardado (LER=<arq.pk> de `medir_visualizador_esforcos.py`). O perfil infla funções de laço curto: medir sem ele.
Uso: xvfb-run -a python perfil_troca_visualizador.py <raiz> <obra.estr> <pavimento> [n=12]"""
import cProfile, os, pickle, pstats, sys, time
RAIZ, ARQ, PAV = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 12
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1"); os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication
app = QApplication([])
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo.analitico import vista as va
from estructo.modelo import arquivo
from estructo_ui.janelas import visualizador_esforcos as vz
projeto = arquivo.abrir(ARQ); ed = projeto.edificios[0]
coleta_lixo.congelar_projetos(); coleta_lixo.congelar_projeto(projeto)
guardados = pickle.load(open(os.environ["LER"], "rb"))
chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1]
             and next(p for p in ed.pavimentos if p.id == va.chave_da_grelha(c)[0]).nome == PAV)
j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", resolver=lambda *_a: guardados[_a[2]], em_segundo_plano=False)
j.show(); app.processEvents(); j.vista.desenhar_agora()
n = j.combinacao.count()
idx = [(1 + k * 5) % n for k in range(N)]
for i in idx[:3]:
    j.combinacao.setCurrentIndex(i)                     # aquece
pr = cProfile.Profile()
ts = []
for i in idx:
    t = time.perf_counter()
    pr.enable(); j.combinacao.setCurrentIndex(i); pr.disable()
    ts.append((time.perf_counter() - t) * 1000)
    app.processEvents()
print("CPU ms por troca (com perfil):", [round(x) for x in ts])
st = pstats.Stats(pr); st.sort_stats("cumulative").print_stats(45)
st.sort_stats("tottime").print_stats(30)
