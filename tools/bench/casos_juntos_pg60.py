"""PG.60 (24/12/2026): tempo e igualdade dos casos do pórtico grande com a estrutura montada uma vez (`solver.casos`)
contra o `resolver_snapshot` de cada um.

    python tools/bench/casos_juntos_pg60.py <volta1 ou volta2 guardada> [quantos casos conferir]

O arquivo é o que `portico_em_etapas` grava na pasta temporária («volta1», «volta2»): copiar enquanto o global roda."""
import os
import pickle
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CAMPOS = ("deslocamentos", "reacoes", "esforcos", "locais")


def conteudo(r):
    saida = [r.hash_snapshot, r.caso, r.conjunto, r.metodo, r.modulos, r.avisos, list(r.eixos.items())[::997]]
    for c in CAMPOS:
        t = getattr(r, c)
        saida += [list(t), t._m.tobytes(), t._puro] if hasattr(t, "_m") else [t]
    return saida


if __name__ == "__main__":
    from estructo.analitico import vtn as vt
    from estructo.analitico.solver import casos as cs
    from estructo.analitico.solver import snapshot as ss
    t0 = time.perf_counter()

    def nota(texto):
        print(f"{time.perf_counter() - t0:7.1f} s  {texto}", flush=True)
    with open(sys.argv[1], "rb") as f:
        snap = pickle.load(f)[0][0]
    conferir = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    nota(f"{len(snap.nos)} nós, {len(snap.barras)} barras, {len(snap.cascas)} cascas, {len(snap.cargas)} + "
         f"{len(snap.cargas_concentradas)} cargas, casos {[(c.id, c.conjunto_id) for c in snap.casos]}")
    snap.hash
    resolver = cs.ResolvedorDeCasos()

    def um(s, caso):
        r = resolver(s, caso)
        nota(f"{caso} pronto")
        return r
    novos = vt.resolver_casos(snap, um)
    resolver = None
    nota("todos os casos, juntos")
    ids = list(novos)
    for caso in ids[:conferir] + ids[-1:]:
        t = time.perf_counter()
        velho = ss.resolver_snapshot(snap, caso)
        nota(f"{caso} sozinho em {time.perf_counter() - t:.1f} s: " +
             ("igual" if conteudo(velho) == conteudo(novos[caso]) else "DIFERENTE"))
