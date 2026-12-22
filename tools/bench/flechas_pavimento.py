"""Flechas de pavimento capturadas do global (FL.1, 15/12/2026): refaz cada uma, mede o tempo e confere o resultado
com o do global capturado e entre ramos (hash por pavimento).

    PYTHONHASHSEED=0 python flechas_pavimento.py <raiz> <pasta das capturas> <saída.json> [n] [filtro]

As capturas saem do global com `tools/bench/flechas_captura/sitecustomize.py`. `n`: repetições de cada (padrão 1);
`filtro`: só os arquivos que contêm o texto. `PERFIL=<arq>` grava o cProfile da 1ª (cumtime). Saídas fora do repo."""
import os, sys, time, json, hashlib, pickle, glob, re

_N = re.compile(r' at 0x[0-9a-f]+')


def assinatura(r) -> str:
    txt = repr(sorted((k, repr(v)) for k, v in r.items()))
    return hashlib.sha256(_N.sub("#", txt).encode()).hexdigest()[:12]


if __name__ == "__main__":
    raiz, pasta, saida = sys.argv[1:4]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    filtro = sys.argv[5] if len(sys.argv) > 5 else ""
    sys.path.insert(0, raiz)
    from estructo.vigas import processamento as vp
    out = {}
    for arq in sorted(glob.glob(os.path.join(pasta, "flecha-*.pickle"))):
        if filtro not in arq:
            continue
        with open(arq, "rb") as f:
            d = pickle.load(f)
        projeto = d["projeto"]
        edificio = next(e for e in projeto.edificios if e.id == d["edificio_id"])
        tempos, sig = [], None
        for k in range(n):
            if os.environ.get("PERFIL") and k == 0 and not out:
                import cProfile
                pr = cProfile.Profile()
                pr.enable()
            t = time.perf_counter()
            r = vp.flechas_do_pavimento(d["snapshot"], d["combinacoes"], projeto, edificio, d["vigas"],
                                        d["ocorrencia"], d["arm_lajes"])
            tempos.append(time.perf_counter() - t)
            if os.environ.get("PERFIL") and k == 0 and not out:
                pr.disable()
                pr.dump_stats(os.environ["PERFIL"])
            s = assinatura(r)
            if sig is not None and s != sig:
                raise SystemExit(f"{arq}: resultado muda entre repetições")
            sig = s
        nome = os.path.basename(arq)
        out[nome] = {"barras": len(d["snapshot"].barras), "global_s": round(d["duracao"], 1),
                     "tempos": [round(x, 2) for x in tempos], "sig": sig,
                     "igual_ao_global": sig == assinatura(d["resultado"])}
        print(nome, out[nome], flush=True)
    with open(saida, "w") as f:
        json.dump(out, f, indent=1)
