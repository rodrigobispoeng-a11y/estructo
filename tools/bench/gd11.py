"""GD.11: quantos renders cada «Gerar detalhamento» faz. gd11.py <raiz> <estr> <saida>"""
import sys, os, time, json
if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    sys.path.insert(0, raiz); os.chdir(raiz)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from tools import emitir_obra as eo
    from estructo.modelo import arquivo as arq
    from estructo import perspectiva as pv
    from estructo.desenho import etapas_detalhamento as ed
    N = {"render": 0, "t": 0.0}
    _r = pv.renderizador
    def renderizador():
        f = _r()
        if f is None: return None
        def g(*a, **k):
            t = time.perf_counter(); d = f(*a, **k); N["render"] += 1; N["t"] += time.perf_counter() - t
            print("  render", round(time.perf_counter() - t, 1), flush=True); return d
        return g
    pv.renderizador = renderizador
    def rodada(rot, projeto):
        e = projeto.edificios[0]
        j = eo.janela_sem_dialogos(projeto, e)
        N["render"] = 0; N["t"] = 0.0
        t = time.perf_counter(); j.gerar_detalhamento(); tt = time.perf_counter() - t
        print(f"{rot}: gerar {tt:.1f} s, renders {N['render']} ({N['t']:.1f} s)", flush=True)
        return j
    p = arq.abrir(estr)
    rodada("1a", p)
    rodada("2a mesma sessao", p)
    arq.salvar(p, saida + "/g11.estr")
    if os.environ.get("REABRIR"):
        from estructo.desenho import perspectivas_folha as pf
        pf._IMAGENS.clear(); pf._GUARDADAS.clear(); pf._LIDAS.clear()
        p2 = arq.abrir(saida + "/g11.estr")
        rodada("3a reaberta", p2)
    os._exit(0)
