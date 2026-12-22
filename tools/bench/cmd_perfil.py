"""Mover detalhe por tipo de folha: tempo do comando e ocupado depois, com perfil opcional.
uso: cmd_perfil.py <raiz> <obra.estr> <saida.json> [n] [perfil_prefixo]"""
import sys, os, time, json, cProfile, pstats, io
RAIZ, ARQ, SAIDA = sys.argv[1:4]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 6
PERF = sys.argv[5] if len(sys.argv) > 5 else ""
sys.path.insert(0, RAIZ); os.chdir(RAIZ)
os.environ.setdefault("ESTRUCTO_SEM_VIGIA", "1")
os.environ.setdefault("ESTRUCTO_PREPARO_FOLHAS", "0")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo.modelo import arquivo
from estructo_ui.janela_principal import JanelaPrincipal
from estructo.desenho import folha as fl
R = {}
PINT = [0.0, 0]; QUEM = []
from estructo_ui.desenho2d import vista as _v2d
_pe = _v2d.CanvasDesenho2D.paintEvent
def _pe2(self, ev):
    t = time.perf_counter(); _pe(self, ev); PINT[0] += time.perf_counter() - t; PINT[1] += 1; QUEM.append((type(self.parent()).__name__, self.isVisible(), ev.rect().width(), ev.rect().height(), round((time.perf_counter() - t)*1000,1)))
_v2d.CanvasDesenho2D.paintEvent = _pe2
def pq(v, q):
    v = sorted(v); k = (len(v) - 1) * q / 100.0; i = int(k); j = min(i + 1, len(v) - 1)
    return round(v[i] + (v[j] - v[i]) * (k - i), 1)
FATIAS = []
def ocioso(maximo_s=60, quieto_ms=400):
    t0 = time.perf_counter(); ultimo = t0; FATIAS.clear()
    while time.perf_counter() - t0 < maximo_s:
        t = time.perf_counter()
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 5)
        dt = (time.perf_counter() - t) * 1000; FATIAS.append(dt)
        if dt > 8: ultimo = time.perf_counter()
        if (time.perf_counter() - ultimo) * 1000 > quieto_ms: break
        time.sleep(0.002)
    return round((ultimo - t0) * 1000, 1)
projeto = arquivo.abrir(ARQ); ed = projeto.edificios[0]
janela = JanelaPrincipal(); janela.abrir_janela_insercao = lambda j: True
janela.resize(1600, 900); janela.show(); app.processEvents()
janela.definir_projeto(projeto, ARQ); ocioso(30)
vistos = {}
for f in ed.folhas:
    vs = fl.vistas_da_folha(ed, f.id)
    if len(vs) < 2: continue
    tipo = f.conteudo or f.titulo.rstrip(" 0123456789")
    vistos.setdefault(tipo, f)
for tipo, f in vistos.items():
    aba = janela.abrir_folha(ed.id, f.id); app.processEvents(); ocioso(60)
    v = aba.vista; vid = [x.id for x in v.vistas()][0]
    ts, ds, ms, cs, ps, ns = [], [], [], [], [], []
    pr = cProfile.Profile() if PERF else None
    pd = cProfile.Profile() if PERF else None
    for _ in range(N):
        if pr: pr.enable()
        PINT[0] = 0.0; PINT[1] = 0; t0 = time.perf_counter(); v.mover(vid, 0.5, 0.0); t1 = time.perf_counter(); app.processEvents(); app.processEvents(); ts.append((time.perf_counter() - t0) * 1000); cs.append((t1 - t0) * 1000); ps.append(PINT[0] * 1000); ns.append(PINT[1])
        if pr: pr.disable(); pd.enable()
        ds.append(ocioso(20, 300)); ms.append(max(FATIAS or [0]))
        if pr: pd.disable()
        janela.pilha_desfazer.undo(); ocioso(20, 300)
    print("  quem", QUEM[-6:]); R[f.titulo] = {"P50": pq(ts, 50), "P95": pq(ts, 95), "depois P50": pq(ds, 50), "maior fatia depois P95": pq(ms, 95), "comando P50": pq(cs, 50), "pintura P50": pq(ps, 50), "pinturas": ns, "tempos": [round(x, 1) for x in ts], "cmds": [round(x, 1) for x in cs]}
    print(f.titulo, R[f.titulo], flush=True)
    if pr:
        s = io.StringIO(); st = pstats.Stats(pr, stream=s); st.sort_stats("cumulative").print_stats(60); st.print_callers("feature_import"); pr.dump_stats(f"{PERF}-{len(R):02d}.prof"); pd.dump_stats(f"{PERF}-{len(R):02d}-depois.prof")
        open(f"{PERF}-{len(R):02d}.txt", "w").write(f.titulo + "\n" + s.getvalue())
    janela.abas_centrais.removeTab(janela.abas_centrais.indexOf(aba)) if hasattr(janela, "abas_centrais") else None
    ocioso(10)
json.dump(R, open(SAIDA, "w"), indent=1, ensure_ascii=False); print("FIM", flush=True)
os._exit(0)
