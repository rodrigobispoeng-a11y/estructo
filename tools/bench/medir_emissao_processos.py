"""Frente EM (emissão): emite todas as folhas de um .estr pela janela, com tempos por fase e pico de memória
(principal + processos). Medir sem perfilador, com `PYTHONHASHSEED=0` e `xvfb-run -a` (Linux).

Uso: python tools/bench/medir_emissao.py <raiz do repo> <arq.estr> <pasta de saída>
Variáveis: PROC=n fixa os processos; SEM_TRAVA=1 anula os conflitos das folhas (para emitir as travadas);
JANELA=s simula a janela «Emitir» aberta s segundos (EM.26);
DUAS=1 emite duas vezes (a 2ª em <saída>_2, com as marcas gravadas na 1ª); CRONOS=1 soma o tempo das funções
principais (`embrulhar` abaixo, só a chamada mais externa); PERFIL=arquivo liga o cProfile no principal (infla ~3×).
Comparar duas saídas: `comparar_saida.py`. A obra e as saídas ficam só no material privado."""
import sys, os, time, json, threading
RAIZ = sys.argv[1]; sys.path.insert(0, RAIZ); os.chdir(RAIZ)
ARQ, SAIDA, PERFIL = sys.argv[2], sys.argv[3], os.environ.get("PERFIL")
os.makedirs(SAIDA, exist_ok=True)
import multiprocessing; multiprocessing.set_start_method("spawn", force=True)
import random; random.seed(0)
if os.environ.get("SEM_TRAVA"):         # aqui fora: os processos (`spawn`) também passam por esta linha
    from estructo.desenho import folha as _fl
    _fl.conflitos_da_folha = lambda *a, **k: []


SEM_PROC = not os.path.isdir("/proc")          # Windows: a memória pelo psutil, se instalado (sem ele, zeros)


def _rss_psutil():
    """(MB do principal, MB da árvore, MB do maior filho)."""
    try:
        import psutil
        eu = psutil.Process()
        filhos = [f.memory_info().rss // 2**20 for f in eu.children(recursive=True)]
        meu = eu.memory_info().rss // 2**20
        return meu, meu + sum(filhos), max(filhos, default=0)
    except ImportError:
        return 0, 0, 0
    except psutil.Error:                      # um processo fechou no meio da leitura
        return 0, 0, 0


def rss_arvore():
    if SEM_PROC:
        return _rss_psutil()[1]
    def filhos(pid):
        out = []
        for d in os.listdir("/proc"):
            if d.isdigit():
                try:
                    if open(f"/proc/{d}/stat").read().split(") ")[1].split()[1] == str(pid):
                        out.append(int(d))
                except OSError:
                    pass
        return out
    tot, fila = 0, [os.getpid()]
    while fila:
        p = fila.pop()
        try:
            for l in open(f"/proc/{p}/status"):
                if l.startswith("VmRSS"):
                    tot += int(l.split()[1]) // 1024
        except OSError:
            pass
        fila += filhos(p)
    return tot


# --- cronômetro sem perfilador: soma o tempo de cada função embrulhada (só a chamada mais externa) ---
import functools
T, N = {}, {}
_ativos = threading.local()


def embrulhar(obj, nome, rot=None):
    f = getattr(obj, nome)
    rot = rot or f"{getattr(obj, '__name__', type(obj).__name__)}.{nome}"

    @functools.wraps(f)
    def w(*a, **k):
        em = getattr(_ativos, "s", None)
        if em is None:
            em = _ativos.s = set()
        if rot in em:
            return f(*a, **k)
        em.add(rot); t = time.perf_counter()
        try:
            return f(*a, **k)
        finally:
            T[rot] = T.get(rot, 0) + time.perf_counter() - t; N[rot] = N.get(rot, 0) + 1; em.discard(rot)
    setattr(obj, nome, w)


def relatorio():
    return {k: (round(v, 2), N[k]) for k, v in sorted(T.items(), key=lambda x: -x[1])}


pico = [0, True, 0, 0]
def rss_filho_max():
    m = 0
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                if open(f"/proc/{d}/stat").read().split(") ")[1].split()[1] == str(os.getpid()):
                    for l in open(f"/proc/{d}/status"):
                        if l.startswith("VmRSS"):
                            m = max(m, int(l.split()[1]) // 1024)
            except OSError:
                pass
    return m
def vigia():
    while pico[1]:
        if SEM_PROC:
            principal, arvore, filho = _rss_psutil()
            pico[0], pico[2], pico[3] = max(pico[0], arvore), max(pico[2], filho), max(pico[3], principal)
            time.sleep(0.5)
            continue
        pico[0] = max(pico[0], rss_arvore()); pico[2] = max(pico[2], rss_filho_max()); pico[3] = max(pico[3], int(open("/proc/self/statm").read().split()[1]) * 4096 // 2**20); time.sleep(0.2)


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import arquivo
    t = time.perf_counter(); p = arquivo.abrir(ARQ); ed = p.edificios[0]; t_abrir = time.perf_counter() - t
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal(); j.resize(1600, 900); j.show(); app.processEvents()
    j.definir_projeto(p, ARQ); app.processEvents()
    if os.environ.get("SEM_PEGAR"):
        from estructo.desenho import emitir as _e; _e._Paralelo.pegar = lambda self, c: None
    if os.environ.get("PROC"):
        j._processos_da_emissao = lambda: int(os.environ["PROC"])
    # SEM_PERSP=1: sem as folhas de perspectiva (o render delas esconde o resto na medida)
    ids = [f.id for f in ed.folhas
           if not (os.environ.get("SEM_PERSP") and "erspect" in f"{f.conteudo}{f.titulo}")]
    tt = {}
    def cron(mod, nome, rot=None):
        f = getattr(mod, nome)
        def w(*a, **k):
            t = time.perf_counter(); r = f(*a, **k); key = rot or nome
            tt[key] = tt.get(key, 0) + time.perf_counter() - t; return r
        setattr(mod, nome, w)
    from estructo.desenho import saida_folha as sf, emitir as em
    for n in ("exportar_pdf_planta",):
        cron(sf, n)
    for n in ("_emitir_planta", "_emitir_memorial", "_gravar_folha"):
        cron(em, n)
    cron(j, "refazer_plantas_das_folhas")
    cron(j, "_gravar_planta")
    if os.environ.get("CRONOS"):
        cr = sys.modules[__name__]
        from estructo.desenho import planta_folha as plf, perspectivas_folha as pf, template_escritorio as te
        from estructo_ui.planta import exportar_dxf as ex
        from estructo_ui.planta.vista import VistaPlanta
        import concurrent.futures as cf
        for o, ns in ((plf, ("separar_tabela", "mesmo_desenho", "trocar_dxf", "dxf_do_texto", "_texto_dxf",
                             "_assinatura")),
                      (sf, ("dxf_da_folha", "exportar_dxf", "exportar_pdf", "_bloco_da_vista", "desenhar_no_canvas",
                            "dxf_da_vista")),
                      (pf, ("imagens_no_dxf",)), (te, ("notas",)), (ex, ("exportar_planta_formas",)),
                      (VistaPlanta, ("carregar",)), (j, ("planta_para_folha", "corte_para_folha", "_executar_dominio")),
                      (cf.Future, ("result",)), (em._Paralelo, ("fechar", "enviar"))):
            for n in ns:
                cr.embrulhar(o, n)
    rss0 = rss_arvore()
    th = threading.Thread(target=vigia, daemon=True); th.start()
    if PERFIL:
        import cProfile; pr = cProfile.Profile(); pr.enable()
    if os.environ.get('EM_LOG'): open(os.environ['EM_LOG'],'a').write(f'inicio 0 {time.time():.2f}\n')
    def emitir(pasta):
        """JANELA=s (EM.26): a janela «Emitir» aberta s segundos, com os processos abrindo e aquecendo; fora do tempo."""
        espera = float(os.environ.get("JANELA") or 0)
        prontos = em.processos_prontos(ed, j._processos_da_emissao()) if espera else None
        if prontos is not None and hasattr(prontos, "adiantar"):       # EM.32
            prontos.adiantar(p, ed, j._desenho_no_processo(), j._conta_da_entrada())
        time.sleep(espera)
        t = time.perf_counter()
        try:
            r = (j._emitir_folhas(ed, pasta, ids, None, True, None, None, prontos) if prontos is not None
                 else j.emitir_folhas(pasta, ids, None, True))
        finally:
            if prontos is not None:
                prontos.fechar()
        return r, time.perf_counter() - t
    r, dt = emitir(SAIDA)
    if os.environ.get("DUAS"):              # EM.19: a 2ª emissão, com o modelo igual (as marcas gravadas na 1ª)
        print(json.dumps({"primeira_s": round(dt, 2), "pico_mb": pico[0], "rss_inicio_mb": rss0, **{k: round(v, 2) for k, v in tt.items()}}), flush=True)
        tt.clear(); pico[0] = 0
        os.makedirs(SAIDA.rstrip("/") + "_2", exist_ok=True)
        r, dt = emitir(SAIDA.rstrip("/") + "_2")
    if os.environ.get('EM_LOG'): open(os.environ['EM_LOG'],'a').write(f'fim 0 {time.time():.2f}\n')
    if PERFIL:
        pr.disable(); pr.dump_stats(PERFIL)
    pico[1] = False; th.join()
    json.dump(r.avisos, open(SAIDA.rstrip("/") + ".avisos.json", "w"), ensure_ascii=False, indent=0)
    print(json.dumps({"folhas": len(ids), "arquivos": len(r.arquivos), "avisos": len(r.avisos), "s": round(dt, 2),
                      "abrir_s": round(t_abrir, 1), "rss_inicio_mb": rss0, "pico_mb": pico[0], "filho_max_mb": pico[2], "principal_mb": pico[3],
                      "processos": j._processos_da_emissao(),
                      **{k: round(v, 2) for k, v in tt.items()}}), flush=True)
    if os.environ.get("CRONOS"):
        print(json.dumps(cr.relatorio(), ensure_ascii=False), flush=True)
    os._exit(0)
