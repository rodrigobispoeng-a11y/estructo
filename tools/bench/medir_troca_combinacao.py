"""VE.18 (21/12/2026): CPU da troca de combinação no visualizador de esforços (P50, mín., máx. de 20 trocas, sem
perfil) com o modelo resolvido guardado (LER=<arq.pk> de `medir_visualizador_esforcos.py`). LP=1 acrescenta o perfil
linha a linha de `atores_diagramas` e `cores_tqs` (pip install line_profiler); FR=1 conta hachuras e estações.
Uso: LER=<arq.pk> xvfb-run -a python medir_troca_combinacao.py <raiz> <obra.estr> <pavimento>"""
import os, sys, pickle, time
RAIZ, ARQ, PAV = sys.argv[1:4]
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1"); os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication
app = QApplication([])
from estructo_ui import coleta_lixo
coleta_lixo.instalar(app)
from estructo.analitico import vista as va
from estructo.analitico import visualizador_esforcos as vea
from estructo.modelo import arquivo
from estructo_ui.janelas import visualizador_esforcos as vz
projeto = arquivo.abrir(ARQ); ed = projeto.edificios[0]
coleta_lixo.congelar_projetos(); coleta_lixo.congelar_projeto(projeto)
guardados = pickle.load(open(os.environ["LER"], "rb"))
chave = next(c for _r, c in va.modelos_do_edificio(ed) if c and not va.chave_da_grelha(c)[1]
             and next(p for p in ed.pavimentos if p.id == va.chave_da_grelha(c)[0]).nome == PAV)
j = vz.VisualizadorEsforcos(projeto, ed, chave, "My", resolver=lambda *_a: guardados[_a[2]], em_segundo_plano=False)
j.show(); app.processEvents(); j.vista.desenhar_agora()
n = j.combinacao.count(); idx = [(1 + k * 5) % n for k in range(20)]
for i in idx[:3]: j.combinacao.setCurrentIndex(i)
ts=[]
for i in idx:
    t=time.process_time(); j.combinacao.setCurrentIndex(i); ts.append((time.process_time()-t)*1000); app.processEvents()
ts.sort(); print("CPU ms troca sem perfil: P50", round(ts[len(ts)//2],1), "min", round(ts[0],1), "max", round(ts[-1],1))
if os.environ.get("FR"):
    for g in vz._ESTRUTURAS_DIAGRAMAS.values():
        geo=g[2]
        if "f" in geo: print("hachuras", len(geo["f"]), "f==0", int((geo["f"]==0).sum()), "estacoes", len(geo["topo_idx"]), "laje_est", int(geo["laje_est"].sum()))
if os.environ.get("LP"):
    from line_profiler import LineProfiler
    lp = LineProfiler(vz.atores_diagramas, vea.cores_tqs)
    lp.enable_by_count()
    for i in idx: j.combinacao.setCurrentIndex(i); app.processEvents()
    lp.disable_by_count(); lp.print_stats(output_unit=1e-3, stripzeros=True)
os._exit(0)
