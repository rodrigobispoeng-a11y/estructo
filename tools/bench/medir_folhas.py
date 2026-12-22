"""Tempo de abrir cada tipo de folha no editor, até o quadro pintado. uso: raiz obra.estr saida.json [n_por_tipo] [perfil]"""
import sys, os, time, json, re, statistics, cProfile, pstats, io
RAIZ = sys.argv[1]; sys.path.insert(0, RAIZ); os.chdir(RAIZ)
ARQ, SAIDA = sys.argv[2], sys.argv[3]
N = int(sys.argv[4]) if len(sys.argv) > 4 else 5
PERFIL = len(sys.argv) > 5 and sys.argv[5] == "perfil"
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo.modelo import arquivo
if os.environ.get('LIMITE'):
    from estructo_ui.folha import desenho_vista as _dvl; _dvl.ORCAMENTO_BYTES = int(os.environ['LIMITE'])
projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
from estructo_ui.janela_principal import JanelaPrincipal
janela = JanelaPrincipal(); janela.resize(1600, 900); janela.show(); app.processEvents()
janela.definir_projeto(projeto, ARQ)
for _ in range(int(os.environ.get('ESPERA','20'))):
    app.processEvents(); time.sleep(0.05)
def rss():
    return int([l for l in open('/proc/self/status') if l.startswith('VmRSS')][0].split()[1])//1024
print('rss antes do preparo', rss(), 'MB', flush=True)
if os.environ.get('PREPARO_ESPERAR'):
    t0p = time.perf_counter()
    while True:
        app.processEvents(); time.sleep(0.02)
        pr = getattr(janela, '_preparo_folhas', None)
        if pr is not None and not pr.ocupado() and time.perf_counter() - t0p > 3: break
        if time.perf_counter() - t0p > 900: break
    from estructo_ui.folha import desenho_vista as _dv
    import resource
    print(f"preparo: {time.perf_counter()-t0p:.1f} s, {pr.preparados if pr else None} moldes, {_dv._peso_guardado/2**20:.0f} MB de moldes, maxrss {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e3:.0f} MB, rss {rss()} MB", flush=True)
def tipo(f):
    t = re.sub(r"[\d]+$", "", (f.titulo or "").strip()).strip()
    return t or "(sem título)"
grupos = {}
for f in ed.folhas:
    grupos.setdefault(tipo(f), []).append(f)
print({k: len(v) for k, v in grupos.items()}, flush=True)
from estructo_ui.folha.vista_folha import AbaFolha
sys.path.insert(0, '/tmp/med/scripts'); import cronos
import importlib
ALVOS=[("estructo_ui.folha.desenho_vista","grupo_do_documento"),("estructo_ui.folha.desenho_vista","dxf_da_vista"),
 ("estructo_ui.folha.desenho_vista","grupo_do_dxf"),("estructo_ui.folha.desenho_vista","grupo_da_tarja"),
 ("estructo.desenho.folha","vistas_em_conflito"),("estructo.desenho.relacao_prancha","desenho"),("estructo.desenho.carimbo","desenhar"),
 ("estructo.desenho.carimbo","dados_do_carimbo"),("estructo.desenho.template_escritorio","carimbo"),
 ("estructo_ui.folha.vista_folha","VistaFolha._desenhar_marca_dagua"),("estructo_ui.folha.vista_folha","VistaFolha.redesenhar"),
 ("estructo_ui.folha.vista_folha","AbaFolha.__init__"),("estructo_ui.folha.vista_folha","VistaFolha.__init__"),
 ("estructo.desenho.saida_folha","dxf_da_vista"),("estructo.desenho.planta_folha","dxf_do_texto"),("estructo_ui.folha.desenho_vista","Molde.grupo"),("estructo_ui.folha.desenho_vista","chave_do_molde"),("estructo_ui.folha.desenho_vista","grupo_do_carimbo"),("estructo_ui.folha.vista_folha","AbaFolha._atualizar_avisos") if False else ("estructo_ui.folha.desenho_vista","_molde_do_dxf"),("estructo_ui.folha.vista_folha","VistaFolha._documentos")]
cronos.instalar([a for a in ALVOS if hasattr(importlib.import_module(a[0]), a[1].split(".")[0])])
for nome in ("propriedades_da_folha","texto_aba_folha"):
    if hasattr(janela, nome):
        orig = getattr(janela, nome)
        def emb(*a, _o=orig, _n=nome, **k):
            t=time.perf_counter()
            try: return _o(*a, **k)
            finally: cronos.T["janela."+_n]+=time.perf_counter()-t; cronos.N["janela."+_n]+=1
        setattr(janela, nome, emb)
RES = {}
def fechar_abas():
    for i in range(janela.abas_centrais.count() - 1, 0, -1):
        if isinstance(janela.abas_centrais.widget(i), AbaFolha):
            janela._remover_aba(i)
    app.processEvents()
FILTRO = os.environ.get('TIPOS')
REABRIR = int(os.environ.get('REABRIR','0'))
for t, fs in grupos.items():
    if FILTRO and not re.search(FILTRO, t): continue
    tempos = []
    passo = max(1, len(fs) // N)
    escolhidas = fs[::passo][:N]
    if REABRIR: escolhidas = escolhidas + escolhidas
    for f in escolhidas:
        pr = cProfile.Profile() if PERFIL else None
        t0 = time.perf_counter(); c0 = time.thread_time()
        if pr: pr.enable()
        aba = janela.abrir_folha(ed.id, f.id)
        ta = time.perf_counter()
        app.processEvents()
        tb = time.perf_counter()
        if aba is not None:
            aba.vista.canvas.viewport().repaint()
        app.processEvents()
        if pr: pr.disable()
        dt = time.perf_counter() - t0; cpu = time.thread_time() - c0
        import threading; vivas = [t.name for t in threading.enumerate()]
        tempos.append(dt)
        if pr:
            s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(40)
            s2 = io.StringIO(); pstats.Stats(pr, stream=s2).sort_stats("tottime").print_stats(25)
            RES.setdefault("perfis", {})[f"{t} | {f.titulo}"] = s.getvalue() + s2.getvalue()
        print(f"{t} | {f.titulo}: {dt*1000:.0f} ms (cpu da tela {cpu*1000:.0f}; abrir {1000*(ta-t0):.0f}, eventos {1000*(tb-ta):.0f}, pintar {1000*(t0+dt-tb):.0f}) {len(vivas)} linhas", flush=True)
        print('   ', cronos.relatorio(), flush=True)
        fechar_abas()
        cronos.relatorio()
    ts = sorted(tempos)
    RES[t] = {"n": len(ts), "p50": statistics.median(ts), "p95": ts[min(len(ts)-1, int(round(0.95*(len(ts)-1))))], "max": ts[-1], "tempos": tempos}
    json.dump(RES, open(SAIDA, "w"), indent=1)
print("FIM rss", rss(), flush=True)
os._exit(0)
