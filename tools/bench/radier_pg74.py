"""O passo «Radier» do global de uma obra grande, com o pórtico lido do arquivo (PG.74, 24/12/2026).

    PYTHONHASHSEED=0 python tools/bench/radier_pg74.py rodar <raiz do código> <obra.estr> <portico.pk> <saida.pk> [perfil]
    python tools/bench/radier_pg74.py comparar <a.pk> <b.pk>

`portico.pk` é o arquivo do pórtico do global (o roteiro do PG.64 o guarda). Escreve o tempo e a memória de cada parte do
passo e guarda o texto de cada radier; `comparar` exige os textos iguais. `perfil`: as funções mais caras, pelo cProfile."""
import pickle
import re
import sys
import time

_ID = re.compile(r" at 0x[0-9a-f]+")


def _mem() -> str:
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            d = dict(li.split(":", 1) for li in f if li.startswith(("VmRSS", "VmHWM")))
        return " ".join(f"{k} {int(v.split()[0]) // 1024} MB" for k, v in sorted(d.items()))
    except OSError:                                # Windows: medir a árvore com o `memoria_processos.py`
        return ""


def rodar(raiz, obra, arq_portico, saida, perfil=""):
    sys.setrecursionlimit(100_000)
    sys.path.insert(0, raiz)
    from estructo import memoria_global as mg
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes import radier as ra
    from estructo.fundacoes import radier_armacao as rar
    from estructo.modelo import arquivo

    def cronometrar(modulo, nome):
        f = getattr(modulo, nome)

        def g(*a, **k):
            t = time.time()
            r = f(*a, **k)
            print(f"  {nome}: {time.time() - t:.1f} s  {_mem()}", flush=True)
            return r
        setattr(modulo, nome, g)
    projeto = arquivo.abrir(obra)
    t = time.time()
    portico = mg.reler_portico(arq_portico)
    print(f"pórtico lido em {time.time() - t:.1f} s  {_mem()}", flush=True)
    for m, n in ((pm, "segunda_ordem_do_projeto"), (cm, "esforcos_de_pilares"), (ra, "ler_solo"), (ra, "ler_esforcos"),
                 (ra, "armar"), (ra, "verificar_puncao"), (rar, "posicoes"), (ra, "dimensionar")):
        cronometrar(m, n)
    prof = None
    if perfil:
        import cProfile
        prof = cProfile.Profile()
        prof.enable()
    t = time.time()
    proc = ra.processar(projeto, projeto.edificios[0], portico)
    print(f"passo do radier: {time.time() - t:.1f} s  {_mem()}; {len(proc.radiers)} radiers; erros: {proc.erros}", flush=True)
    if prof is not None:
        import pstats
        prof.disable()
        pstats.Stats(prof).sort_stats("cumulative").print_stats(45)
    with open(saida, "wb") as f:
        pickle.dump({**{k: _ID.sub("", repr(r)) for k, r in proc.radiers.items()}, "erros": repr(proc.erros)}, f)


def comparar(a, b):
    with open(a, "rb") as f, open(b, "rb") as g:
        a, b = pickle.load(f), pickle.load(g)
    dif = [k for k in a.keys() | b.keys() if a.get(k) != b.get(k)]
    print(f"{len(a)} e {len(b)} textos ({sum(map(len, a.values()))} caracteres); {len(dif)} diferentes")
    for k in dif:
        x, y = a.get(k, ""), b.get(k, "")
        i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        print(" ", k, "|", x[max(0, i - 80):i + 80], "|", y[max(0, i - 80):i + 80])


if __name__ == "__main__":
    {"rodar": rodar, "comparar": comparar}[sys.argv[1]](*sys.argv[2:])
