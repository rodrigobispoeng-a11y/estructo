"""Gerar, carregar e resolver a grelha de plantas de uma obra, com o tempo e o hash de cada etapa (PG.79 a PG.81).

    PYTHONHASHSEED=0 python tools/bench/grelhas_pg79.py <raiz do código> <obra.estr> [parte do nome da planta ...]

Sem nome de planta, todas. Rode uma vez para cada ramo (ou com `ESTRUCTO_NUCLEO=python`) e compare os hashes: têm de ser
iguais. Até três casos de carga por planta. Um processo por ramo, sem outra tarefa ao lado."""
import hashlib
import sys
import time

if __name__ == "__main__":
    raiz, obra, *partes = sys.argv[1:]
    sys.path.insert(0, raiz)
    from estructo.analitico import cargas, grelha
    from estructo.analitico.solver import nucleo, snapshot
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(obra)
    edificio = projeto.edificios[0]
    dados = [0.0]
    original = nucleo.dados_dos_elementos

    def cronometrado(p):
        t = time.perf_counter()
        r = original(p)
        dados[0] += time.perf_counter() - t
        return r
    nucleo.dados_dos_elementos = cronometrado

    def medir(f, *args):
        t = time.perf_counter()
        r = f(*args)
        return r, time.perf_counter() - t, hashlib.sha256(repr(r).encode()).hexdigest()[:12]

    for pav in edificio.pavimentos:
        if partes and not any(p in pav.nome for p in partes):
            continue
        g, tg, hg = medir(grelha.gerar, projeto, edificio, pav.id)
        c, tc, hc = medir(cargas.carregar_grelha, projeto, edificio, g, pav.id)
        dados[0] = 0.0
        casos = sorted({x.caso for x in c.cargas})[:3]
        try:
            _r, ts, hs = medir(lambda: [snapshot.resolver_snapshot(c, k) for k in casos])
        except Exception as exc:                 # planta que não resolve (sem apoio, com erro): registra e segue
            ts, hs = 0.0, f"não resolve ({type(exc).__name__})"
        print(f"{pav.nome}: {len(g.barras)} barras; gerar {tg:.2f} s {hg}; carregar {tc:.2f} s {hc}; "
              f"resolver {ts:.2f} s (dados das barras {dados[0]:.2f}) {hs}", flush=True)
