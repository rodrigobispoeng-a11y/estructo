"""Assinatura das folhas de um .estr (como folhas_it). sig_estr.py <raiz> <estr> <saida.json>"""
import sys, os, json, hashlib, re
if __name__ == "__main__":
    raiz, ent, saida = sys.argv[1:4]
    sys.path.insert(0, raiz); os.chdir(raiz)
    from estructo.modelo import arquivo as arq
    from estructo.desenho import documento as dd_, planta_folha as plf
    from estructo.aplicacoes.detalhar import _sem_ids as _sid
    projeto = arq.abrir(ent); projeto = projeto[0] if isinstance(projeto, tuple) else projeto
    edificio = projeto.edificios[0]
    docs = {d.id: d for d in edificio.documentos}
    _r = re.compile(r"'[0-9a-f]{12}'|'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'")
    folhas = []
    for f in edificio.folhas:
        vs = []
        for v in edificio.vistas_folha:
            if v.folha_id != f.id: continue
            d = docs.get(v.documento_id)
            ap = (d.aplicacao or {}) if d is not None else {}
            h = plf._assinatura(plf.dxf_do_texto(ap["dxf"]))[:10] if ap.get("dxf") else (hashlib.sha1(_r.sub("'ID'", repr(_sid(dd_.para_dict(d)["objetos"]))).encode()).hexdigest()[:10] if d is not None else "-")
            if d is not None and d.nome == "Simbologia": h = "simb"
            vs.append((d.nome if d else "?", tuple(round(x, 3) for x in v.posicao), v.escala, tuple(v.origem), h))
        folhas.append((f.titulo, f.formato, f.conteudo, tuple(f.area_corte or ()), f.planta_no_pe, sorted(vs)))
    lajes = sorted((d.nome, hashlib.sha1(_r.sub("'ID'", repr(_sid(dd_.para_dict(d)))).encode()).hexdigest()[:10])
                   for d in edificio.documentos if (d.aplicacao or {}).get("tipo") == "laje")
    from dataclasses import asdict
    cabos = sorted(_r.sub("'ID'", repr(sorted(repr(asdict(c)) for c in getattr(p, "cabos_laje", ()) or ()))) for p in edificio.pavimentos)
    rpus = sorted(_r.sub("'ID'", repr(sorted(repr(asdict(c)) for c in getattr(p, "rpus", ()) or ()))) for p in edificio.pavimentos)
    vigas = sorted(_r.sub("'ID'", repr(asdict(v))) for p in edificio.pavimentos for v in p.vigas)
    import hashlib as _h
    extra = {k: _h.sha1(repr(v).encode()).hexdigest()[:12] for k, v in (("cabos", cabos), ("rpus", rpus), ("vigas", vigas))}
    cortes = [(c.titulo, getattr(c, "tipo", "")) for c in edificio.cortes]
    json.dump({"folhas": folhas, "lajes": lajes, "cortes": cortes, "ndocs": len(edificio.documentos), **extra}, open(saida, "w"), ensure_ascii=False, indent=0)
    print(len(folhas), len(lajes), len(edificio.documentos))
    os._exit(0)
