"""Memória de uma etapa do pórtico grande (`portico_em_etapas._resolver`), sozinha num processo (PG.67, 24/12/2026).

    python tools/bench/portico_etapa_pg67.py preparar <portico.pk> <volta.pk>
    PYTHONHASHSEED=0 python tools/bench/portico_etapa_pg67.py preparar-<nome> <raiz do código> <obra.estr> <volta.pk> <prefixo>
    PYTHONHASHSEED=0 python tools/bench/portico_etapa_pg67.py <nome> <raiz do código> <obra.estr> <volta.pk> <prefixo><nome>
    PYTHONHASHSEED=0 python tools/bench/portico_etapa_pg67.py juntar <raiz do código> <obra.estr> <volta.pk> <prefixo das partes>
    python tools/bench/portico_etapa_pg67.py comparar <raiz do código> <a.pk> <b.pk>

`nome`: principal, enrijecido ou vtn. Antes da PG.67 não havia o passo `preparar-`. `preparar` tira do pórtico guardado (privado/DESEMPENHO/OBRA7-pilares-pg64) o arquivo da volta montada. A rodada amostra
a residente (RSS) e a comprometida (VmData, o que mais parece com o «private bytes» do Windows: conta o que a SuperLU
reserva e não usa) e diz em que passo cada pico caiu. `juntar`: a última etapa, com a 2ª ordem das vigas; grava <prefixo>portico e
imprime o hash de tudo o que vai nele (`portico_memoria.impressao`) e o dos fatores das vigas. `comparar`: os resultados bit a bit. Só Linux (lê /proc)."""
import os
import pickle
import sys
import threading
import time


def _mb() -> tuple[int, int]:
    d = {}
    with open("/proc/self/status", encoding="ascii") as f:
        for li in f:
            if li.startswith(("VmRSS:", "VmData:")):
                d[li[:6]] = int(li.split()[1]) // 1024
    return d["VmRSS:"], d["VmData"]


def _preparar(portico: str, volta: str) -> None:
    sys.path.insert(0, os.getcwd())
    with open(portico, "rb") as f:
        p = pickle.load(f)
    with open(volta, "wb") as f:
        pickle.dump(((p[0], (None, None), []), None), f, pickle.HIGHEST_PROTOCOL)


def _rodar(nome: str, raiz: str, obra: str, volta: str, saida: str) -> None:
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from estructo.analitico.solver import casos, nucleo, snapshot
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.aplicacoes import portico_em_etapas as pe
    from estructo.modelo import arquivo as arq
    from estructo.vigas import processamento as pv
    from estructo.vigas import segunda_ordem as so

    projeto = arq.abrir(obra)
    pv.iniciar_processo(projeto)
    t0, passo, picos, fim = time.perf_counter(), ["início"], {}, threading.Event()

    def amostrar():
        while not fim.wait(0.01):
            r, d = _mb()
            a = picos.get(passo[-1], (0, 0))
            picos[passo[-1]] = max(a[0], r), max(a[1], d)
    threading.Thread(target=amostrar, daemon=True).start()

    def medir(dono, atributo, texto):
        f = getattr(dono, atributo, None)
        if f is None:
            return

        def envolvida(*a, **kw):
            passo.append(texto)
            try:
                return f(*a, **kw)
            finally:
                r, d = _mb()
                print(f"{time.perf_counter() - t0:6.1f} s  fim de {texto}: {r} MB, comprometida {d}", flush=True)
                passo.pop()
        setattr(dono, atributo, envolvida)
    for dono, atributo, texto in (
            (pe, "_ler", "ler a volta"), (pe, "_gravar", "gravar"), (casos._Estrutura, "__init__", "estrutura"),
            (snapshot, "_montar", "elementos"), (nucleo, "PilhasDeRigidez", "pilhas"),
            (nucleo, "montar_e_reduzir", "montar e reduzir"), (nucleo, "_somar_molas", "somar"),
            (nucleo, "_fatorar", "fatorar"), (nucleo, "_lu_simetrica", "SuperLU"),
            (nucleo, "_conferir_pivos", "pivôs"), (nucleo, "solucao", "solução"), (pm, "resolver_volta", "juntar"),
            (so, "do_projeto", "2ª ordem do principal"), (so, "dos_auxiliares", "2ª ordem dos auxiliares")):
        medir(dono, atributo, texto)
    r0 = _mb()
    if nome.startswith("preparar-"):
        pe._preparar(projeto.edificios[0].id, volta, [nome[9:]], saida)
    elif nome == "juntar":
        from estructo.execucao_global import _segunda_ordem_das_vigas
        pe._juntar(projeto.edificios[0].id, volta, {n: saida + n for n in ("principal", "enrijecido", "vtn")}, True,
                   saida + "portico", _segunda_ordem_das_vigas)
    else:
        pe._resolver(projeto.edificios[0].id, volta, nome, saida)
    fim.set()
    print(f"\n{nome}: {time.perf_counter() - t0:.1f} s, antes de começar {r0[0]} MB")
    for passo_, (r, d) in sorted(picos.items(), key=lambda x: -x[1][1]):
        print(f"  {passo_:18s} pico {r:6d} MB  comprometida {d:6d} MB")
    print(f"  TOTAL              pico {max(p[0] for p in picos.values()):6d} MB  "
          f"comprometida {max(p[1] for p in picos.values()):6d} MB")
    if nome == "juntar":
        import hashlib

        from tools.bench.portico_memoria import impressao
        p = pe._ler(saida + "portico")
        fatores = repr([getattr(p, a) for a in (so.ATRIBUTO, so.ATRIBUTO_AUXILIARES)])
        print("pórtico", impressao(p), "fatores das vigas", hashlib.sha256(fatores.encode()).hexdigest()[:16], len(fatores))


def _comparar(raiz: str, a: str, b: str) -> None:
    sys.path.insert(0, raiz)
    with open(a, "rb") as fa, open(b, "rb") as fb:
        (ha, ra), (hb, rb) = pickle.load(fa), pickle.load(fb)
    assert ha == hb and list(ra) == list(rb)
    for caso in ra:
        x, y = ra[caso], rb[caso]
        for campo in vars(x) if hasattr(x, "__dict__") else x.__dataclass_fields__:
            v, w = getattr(x, campo), getattr(y, campo)
            m, n = getattr(v, "_m", None), getattr(w, "_m", None)
            if m is not None:
                assert list(v) == list(w) and m.tobytes() == n.tobytes(), (caso, campo)
            else:
                assert repr(v) == repr(w), (caso, campo)
    print("iguais bit a bit:", len(ra), "casos")


if __name__ == "__main__":
    {"preparar": _preparar, "comparar": _comparar}.get(sys.argv[1], lambda *a: _rodar(sys.argv[1], *a))(*sys.argv[2:])
