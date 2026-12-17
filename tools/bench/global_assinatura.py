"""Assinatura do resultado do global de um .estr (RR.8, 15/12/2026): tempo, passos e um hash por viga processada e
por documento, para conferir que uma otimização não muda nada (rodar na main e no ramo e comparar as pastas).

    PYTHONHASHSEED=0 ESTRUCTO_MEMORIA_LANCES=<pasta nova>/lances python global_assinatura.py <raiz> <obra.estr> <saída>

A memória das grelhas fica na pasta irmã da de lances (`memoria-grelhas`): uma pasta nova por rodada, senão a 2ª
reaproveita a 1ª (RR.9, notebook). No Windows os arquivos saem em UTF-8 e o id() das `marcas` também se normaliza.
`GRUPOS` (ex.: formas,grelhas,portico,lajes,vigas) e `DETALHAR=0` medem só parte do global (OBRA-7 sem pilares).
`GUARDAR_GRELHAS=1` mede também a gravação das grelhas em disco que a janela faz ao fim do global (GD.9), 1ª e 2ª vez.

Grava <saída>/sig.json e v-<viga>.txt; ids de objeto do Python, endereços e uuids saem do texto antes de comparar
(`marcas` da armação usa id() como chave). A obra entra por parâmetro e as saídas ficam fora do repositório."""
import os, sys, time, json, hashlib
if __name__ == "__main__":
    raiz, obra, saida = sys.argv[1:4]
    sys.path.insert(0, raiz); os.chdir(raiz); os.makedirs(saida, exist_ok=True)
    import multiprocessing; multiprocessing.set_start_method("spawn", force=True)
    from estructo import processamento as pr
    from estructo.modelo import arquivo as arq
    from tools import emitir_obra as eo
    projeto = arq.abrir(obra); edificio = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, edificio)
    t = time.perf_counter()
    # RR.14: GRUPOS=formas,grelhas,portico (padrão: todos) e DETALHAR=0 para medir só parte do global (OBRA-7)
    grupos = tuple(os.environ["GRUPOS"].split(",")) if os.environ.get("GRUPOS") else tuple(g[0] for g in pr.GRUPOS)
    r = j.processar_global(grupos, edificio=edificio, detalhar=os.environ.get("DETALHAR", "1") != "0")
    dur = time.perf_counter() - t
    out = {"global": round(dur, 1), "passos": {str(k): round(v, 1) for k, v in r.duracao.items()}}
    import re
    # RR.12: também os ids de 12 hex (com ou sem letra na frente) dos documentos que o detalhamento cria a cada
    # rodada; sem isso o hash dos documentos mudava de uma rodada para outra da mesma main
    # RR.9 (17/12/2026): no Windows o id() das chaves de `marcas` tem 12–13 algarismos (no Linux, 15 com 13/14 na frente)
    _N = re.compile(r' at 0x[0-9a-f]+|\b1[34][0-9]{13}\b|\b[0-9]{12,16}(?=: )|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
                    r'|\b[A-Za-z]?[0-9a-f]{12}\b')
    def h(x):
        x = _N.sub('#', x) if isinstance(x, str) else x
        return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:12]
    vig = {}
    for pid, proc in sorted(r.vigas.items()):
        for vid, vp in sorted(proc.vigas.items()):
            d = {k: v for k, v in vars(vp).items()}
            txt = repr(sorted((k, repr(v)) for k, v in d.items())); open(os.path.join(saida, "v-" + vp.nome + ".txt"), "w", encoding="utf-8").write(_N.sub("#", txt)); vig[f"{pid}:{vp.nome}"] = h(repr(sorted((k, repr(v)) for k, v in d.items())))
    out["vigas"] = h(vig); out["n_vigas"] = len(vig)
    docs = {}
    for d in edificio.documentos:            # RR.12: nomes repetidos (V1 de cada planta) não se sobrepõem
        chave = d.nome + "|" + d.tipo
        while chave in docs:
            chave += "'"
        docs[chave] = h(repr(d.objetos))
        open(os.path.join(saida, "d-" + chave.replace("/", "_").replace("|", "_") + ".txt"), "w", encoding="utf-8").write(
            _N.sub("#", repr(d.objetos)))
    out["docs"] = h(docs); out["n_docs"] = len(docs)
    out["erros_vigas"] = dict(r.erros_vigas)
    out["erros"] = {str(k): v[:300] for k, v in r.erros.items()}      # RR.39: o erro do passo (o pórtico que não monta)
    if os.environ.get("GUARDAR_GRELHAS"):
        # RR.17: o que a janela faz ao fim do global (GD.9), duas vezes: a 2ª é a do 2º global sem mudança
        from estructo.analitico import memoria_grelhas as mgr
        assin = pr.assinaturas_da_analise(edificio, projeto.criterios)
        for rotulo in ("guardar_grelhas_1", "guardar_grelhas_2"):
            t = time.perf_counter()
            out[rotulo + "_n"] = mgr.guardar(edificio, assin, dict(r.vigas))
            out[rotulo] = round(time.perf_counter() - t, 2)
        if out["guardar_grelhas_1_n"] < len(r.vigas):         # a planta que não se deixa guardar, e por quê
            import pickle
            for pid, g in r.vigas.items():
                try:
                    pickle.dumps(g, protocol=5)
                except Exception as erro:                    # noqa: BLE001
                    out.setdefault("grelhas_sem_pickle", {})[pid] = repr(erro)[:300]
    json.dump({"resumo": out, "vigas": vig, "docs": docs}, open(os.path.join(saida, "sig.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(out), flush=True)
    os._exit(0)
