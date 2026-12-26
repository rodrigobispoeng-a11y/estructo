"""Monta as folhas a partir do projeto gravado antes delas. folhas_it.py <raiz> <entrada.estr> <saida.json> [perfil.prof]"""
import sys, os, time, json, hashlib
if __name__ == "__main__":
    raiz, ent, saida = sys.argv[1:4]; perf = sys.argv[4] if len(sys.argv) > 4 else None
    sys.path.insert(0, raiz); os.chdir(raiz)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from tools import emitir_obra as eo
    from estructo.desenho import etapas_detalhamento as ed, gerar_folhas as gf
    from estructo.modelo import arquivo as arq
    ed.renderizar_perspectivas = lambda *a, **k: 0
    projeto = arq.abrir(ent) if hasattr(arq, "abrir") else arq.carregar(ent)
    projeto = projeto[0] if isinstance(projeto, tuple) else projeto
    edificio = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, edificio)
    j._etapa_protensao = lambda *a, **k: True
    T = {}
    if os.environ.get("CRONOS"):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import cronos
        cronos.instalar([(m, n) for m, n in (x.split(":") for x in os.environ["CRONOS"].split(","))])
    orig = gf.gerar
    def w(*a, **k):
        import cProfile
        pr = cProfile.Profile() if perf else None
        t = time.perf_counter()
        if pr: pr.enable()
        r = orig(*a, **k)
        if pr: pr.disable(); pr.dump_stats(perf)
        T["folhas"] = round(time.perf_counter() - t, 2); return r
    gf.gerar = w
    t = time.perf_counter(); j.gerar_detalhamento(); T["gerar"] = round(time.perf_counter() - t, 2)
    # assinatura: folhas, vistas (documento, posição, escala) e textos dos documentos nas folhas
    docs = {d.id: d for d in edificio.documentos}
    from estructo.desenho import documento as dd_
    from estructo.aplicacoes.detalhar import _sem_ids as _sid
    folhas = []
    for f in edificio.folhas:
        vs = []
        for v in edificio.vistas_folha:
            if v.folha_id != f.id: continue
            d = docs.get(v.documento_id)
            ap = (d.aplicacao or {}) if d is not None else {}
            from estructo.desenho import planta_folha as plf
            h = plf._assinatura(plf.dxf_do_texto(ap["dxf"]))[:10] if ap.get("dxf") else (hashlib.sha1(repr(_sid(dd_.para_dict(d)["objetos"])).encode()).hexdigest()[:10] if d is not None else "-")
            if d is not None and d.nome == "Simbologia": h = "simb"
            vs.append((d.nome if d else "?", tuple(round(x, 3) for x in v.posicao), v.escala, tuple(v.origem), h))
        folhas.append((f.titulo, f.formato, sorted(vs)))
    json.dump({"T": T, "folhas": folhas}, open(saida, "w"), ensure_ascii=False, indent=0)
    print(T, len(folhas), flush=True)
    if os.environ.get("CRONOS"): print(cronos.relatorio().replace("; ", "\n"))
    os._exit(0)
