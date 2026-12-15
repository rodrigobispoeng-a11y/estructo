"""Mede emitir_obra com tempos de cada etapa do «Gerar detalhamento». gd.py <raiz> <pasta|.estr> <saida> <rotulo>"""
import sys, os, time, json
if __name__ == "__main__":
    raiz, pasta, saida, rotulo = sys.argv[1:5]
    sys.path.insert(0, raiz); os.chdir(raiz)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.makedirs(saida, exist_ok=True)
    from tools import emitir_obra as eo
    from estructo.modelo import arquivo as arq
    from estructo_ui.principal import referencias as ref
    from estructo.desenho import etapas_detalhamento as ed, gerar_folhas as gf
    T = {}
    if os.environ.get("CRONOS"):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import cronos
        cronos.instalar([(m, n) for m, n in (x.split(":") for x in os.environ["CRONOS"].split(","))])
    def cron(obj, nome, rot):
        f = getattr(obj, nome)
        def w(*a, **k):
            t = time.perf_counter(); r = f(*a, **k); T[rot] = round(T.get(rot, 0) + time.perf_counter() - t, 2)
            json.dump(T, open(saida + "/tempos.json", "w"), indent=0); print(rot, T[rot], flush=True); return r
        setattr(obj, nome, w)
    if os.environ.get("SEM_RENDER"): ed.renderizar_perspectivas = lambda *a, **k: 0
    cron(ed, "renderizar_perspectivas", "gd.render")
    cron(ed, "protensao", "gd.protensao")
    cron(gf, "gerar", "gd.gerar_folhas")
    _jsd = eo.janela_sem_dialogos
    def jsd(projeto, edificio):
        j = _jsd(projeto, edificio)
        for nome in ("processar_global", "gerar_detalhamento", "emitir_folhas", "otimizar_textos_lajes", "encomendar_textos_lajes", "_etapa_protensao", "_executar_dominio", "_configurar"):
            if hasattr(j, nome):
                f = getattr(j, nome)
                def w(*a, _f=f, _n=nome, **k):
                    t = time.perf_counter(); r = _f(*a, **k); T[_n] = round(T.get(_n, 0) + time.perf_counter() - t, 2)
                    json.dump(T, open(saida + "/tempos.json", "w"), indent=0); print(_n, T[_n], flush=True)
                    if _n == "gerar_detalhamento" and os.environ.get("CRONOS"):
                        print("CRONOS " + cronos.relatorio().replace("; ", "\nCRONOS "), flush=True)
                    if _n == "gerar_detalhamento":
                        arq.salvar(projeto, saida + f"/{rotulo}-gerado.estr")
                    if _n == "processar_global":
                        for _k in ("_executar_dominio", "_configurar"): T.pop(_k, None)
                        if os.environ.get("CRONOS"): cronos.relatorio()
                        arq.salvar(projeto, saida + f"/{rotulo}-processado.estr")
                    return r
                setattr(j, nome, w)
        return j
    eo.janela_sem_dialogos = jsd
    sys.argv = ["emitir_obra", pasta, saida + "/out", "--rotulo", rotulo]
    if os.environ.get("OBRA_JSON"):                 # dados da obra (carimbo), fora do repositório
        sys.argv += ["--obra", os.environ["OBRA_JSON"]]
    t = time.perf_counter(); rc = eo.main(); T["total"] = round(time.perf_counter() - t, 1)
    json.dump(T, open(saida + "/tempos.json", "w"), indent=0); print(T, flush=True)
    os._exit(rc or 0)
