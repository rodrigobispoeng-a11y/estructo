"""A 2ª ordem global e os esforços dos lances de pilar de uma obra grande, com o pórtico lido do arquivo (PG.71).

    PYTHONHASHSEED=0 python tools/bench/segunda_ordem_pg71.py rodar <raiz do código> <obra.estr> <portico.pk> <saida.pk>
    python tools/bench/segunda_ordem_pg71.py comparar <a.pk> <b.pk>

`portico.pk` é o arquivo do pórtico do global (o que `memoria_global.reler_portico` lê; o roteiro do PG.64 o guarda). Escreve o tempo de cada parte de `esforcos_do_dimensionamento` e
guarda os esforços e os avisos; `comparar` exige os números iguais bit a bit."""
import pickle
import sys
import time


def rodar(raiz, obra, arq_portico, saida):
    sys.setrecursionlimit(100_000)
    sys.path.insert(0, raiz)
    from estructo import memoria_global as mg
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import p_delta as pd
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import arquivo

    def cronometrar(modulo, nome):
        f = getattr(modulo, nome)

        def g(*a, **k):
            t = time.time()
            r = f(*a, **k)
            print(f"  {nome}: {time.time() - t:.1f} s", flush=True)
            return r
        setattr(modulo, nome, g)
    projeto = arquivo.abrir(obra)
    t = time.time()
    portico = mg.reler_portico(arq_portico)
    print(f"pórtico lido em {time.time() - t:.1f} s", flush=True)
    for m, n in ((pm, "segunda_ordem_do_projeto"), (pm, "mapa_do_auxiliar"), (pm, "esforcos_da_transicao"),
                 (pm, "esforcos_do_vtn"), (pm, "combinacoes_do_elastico"), (cm, "esforcos_de_pilares"), (pd, "segunda_ordem")):
        cronometrar(m, n)
    t = time.time()
    esforcos, avisos, pdelta = pm.esforcos_do_dimensionamento(projeto, projeto.edificios[0], portico)
    print(f"esforços do dimensionamento: {time.time() - t:.1f} s, {len(esforcos)} esforços", flush=True)
    with open(saida, "wb") as f:
        pickle.dump(([repr(e) for e in esforcos], avisos, pdelta), f)


def comparar(a, b):
    with open(a, "rb") as f, open(b, "rb") as g:
        a, b = pickle.load(f), pickle.load(g)
    dif = [(x, y) for x, y in zip(a[0], b[0]) if x != y]
    print(f"{len(a[0])} e {len(b[0])} esforços; {len(dif)} diferentes; avisos iguais: {a[1] == b[1]}; P-Δ igual: {a[2] == b[2]}")
    for x, y in dif[:5]:
        print(" ", x, "\n ", y)


if __name__ == "__main__":
    {"rodar": rodar, "comparar": comparar}[sys.argv[1]](*sys.argv[2:])
