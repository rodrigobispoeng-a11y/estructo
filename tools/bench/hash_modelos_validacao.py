"""Pórtico e flechas das lajes dos sete modelos de validação, num JSON, para provar que uma correção não os muda (ou
quais muda, e aí roda o placar contra o TQS). Rodar na raiz de antes e na de depois, com os mesmos .estr.

    python hash_modelos_validacao.py <raiz> --gravar <pasta>                 grava os sete .estr
    python hash_modelos_validacao.py <raiz> <pasta> <saida.json> [modelo,...]   SEM_PORTICO=1 ou SEM_FLECHAS=1 pulam
    python hash_modelos_validacao.py --comparar <a.json> <b.json>"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

MODELOS = {"cargas-16b": ("obra_padrao_cargas_tqs", "projeto_cargas", 16), "obra-padrao": ("obra_padrao_tqs", "projeto_padrao"),
           "geometria": ("obra_padrao_geo_tqs", "projeto_geometria"), "lajes": ("obra_padrao_lajes_tqs", "projeto_lajes"),
           "transicao": ("obra_padrao_trans_tqs", "projeto_transicao", 5),
           "protendidas": ("obra_padrao_prot_tqs", "projeto_protendidas", 5, True),
           "puncao": ("obra_padrao_puncao_tqs", "projeto_puncao")}


def medir(caminho: Path) -> dict:
    from estructo.analitico import flechas_grelha as fg
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(str(caminho))
    e = projeto.edificios[0]
    out = {}
    if os.environ.get("SEM_PORTICO") != "1":
        snap, resultados, *_resto = pm.portico_resolvido(projeto, e, extras=False)
        desl = [(c, n, *map(float, d)) for c, r in sorted(resultados.items()) for n, d in sorted(r.deslocamentos.items())]
        out["portico"] = {"hash": snap.hash, "nos": len(snap.nos), "barras": len(snap.barras),
                          "deslocamentos": hashlib.sha256(repr(desl).encode()).hexdigest()[:16]}
    if os.environ.get("SEM_FLECHAS") != "1":
        vistos = set()
        for inst in e.instancias():
            p = next(x for x in e.pavimentos if x.id == inst.pavimento_id)
            if inst.pavimento_id in vistos or not p.lajes:
                continue
            vistos.add(inst.pavimento_id)
            try:
                fl = fg.calcular(projeto, e, inst.pavimento_id, inst.indice)
                out["flechas " + p.nome] = {f"{la.nome} {k}": repr(la) for k, la in enumerate(fl.lajes)}
            except Exception as exc:  # noqa: BLE001 - o erro também se compara
                out["flechas " + p.nome] = f"{type(exc).__name__}: {exc}"[:300]
    return out


if __name__ == "__main__":
    if sys.argv[1] == "--comparar":
        a, b = (json.load(open(x, encoding="utf-8")) for x in sys.argv[2:4])
        for m in sorted(set(a) | set(b)):
            dif = [k for k in sorted(set(a.get(m, {})) | set(b.get(m, {}))) if a.get(m, {}).get(k) != b.get(m, {}).get(k)]
            print(m, "IGUAL" if not dif else f"MUDA: {dif}", f"({len(a.get(m, {}))} itens)")
        raise SystemExit
    raiz = sys.argv[1]
    sys.path.insert(0, raiz)
    os.environ["ESTRUCTO_MEMORIA_GLOBAL"] = ""
    if sys.argv[2] == "--gravar":
        import importlib

        from estructo.modelo import arquivo
        pasta = Path(sys.argv[3])
        pasta.mkdir(parents=True, exist_ok=True)
        for nome, (modulo, funcao, *args) in MODELOS.items():
            arquivo.salvar(getattr(importlib.import_module("tools." + modulo), funcao)(*args), pasta / f"{nome}.estr")
        raise SystemExit
    pasta, saida = Path(sys.argv[2]).resolve(), Path(sys.argv[3])
    feitos = {}
    for nome in (sys.argv[4].split(",") if len(sys.argv) > 4 else MODELOS):
        t = time.perf_counter()
        feitos[nome] = medir(pasta / f"{nome}.estr")
        print(nome, f"{time.perf_counter() - t:.0f} s", feitos[nome].get("portico", ""), flush=True)
        saida.write_text(json.dumps(feitos, ensure_ascii=False, indent=1), encoding="utf-8")
