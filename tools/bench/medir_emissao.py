"""Emissão: emite as folhas pedidas e mede tempo por etapa. Uso: medir_emissao.py <raiz> <obra.estr> <pasta_saida>
Ambiente: PERFIL=<arquivo.prof> grava cProfile; SEM_PERSP=1 pula perspectivas."""
import sys, os, time, json
RAIZ = sys.argv[1]; sys.path.insert(0, RAIZ); os.chdir(RAIZ)
ARQ, SAIDA, PERFIL = sys.argv[2], sys.argv[3], os.environ.get("PERFIL")
os.makedirs(SAIDA, exist_ok=True)
import random; random.seed(0)
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo.modelo import arquivo
p = arquivo.abrir(ARQ); ed = p.edificios[0]
from estructo_ui.janela_principal import JanelaPrincipal
j = JanelaPrincipal(); j.resize(1600, 900); j.show(); app.processEvents()
j.definir_projeto(p, ARQ); app.processEvents()
ids = [f.id for f in ed.folhas if not os.environ.get("SEM_PERSP") or "Perspect" not in f.titulo]
from estructo.desenho import template_escritorio as te
tc = [0.0, 0]
orig = te.inserir_carimbo_no_dxf
def med(*a, **k):
    t = time.perf_counter(); r = orig(*a, **k); tc[0] += time.perf_counter() - t; tc[1] += 1; return r
te.inserir_carimbo_no_dxf = med
from estructo.desenho import saida_folha as sf
tt = {}
def cron(nome):
    f = getattr(sf, nome)
    def w(*a, **k):
        t = time.perf_counter(); r = f(*a, **k); tt[nome] = tt.get(nome, 0) + time.perf_counter() - t; return r
    setattr(sf, nome, w)
for n in ("exportar_dxf", "exportar_pdf", "desenhar_no_canvas", "dxf_da_folha"):
    cron(n)
if PERFIL:
    import cProfile; pr = cProfile.Profile(); pr.enable()
t = time.perf_counter()
r = j.emitir_folhas(SAIDA, ids, None, True)
dt = time.perf_counter() - t
if PERFIL:
    pr.disable(); pr.dump_stats(PERFIL)
print(json.dumps({"folhas": len(ids), "s": round(dt, 2), "carimbo_s": round(tc[0], 2), "carimbos": tc[1], **{k: round(v, 2) for k, v in tt.items()}}), flush=True)
os._exit(0)
