"""Os lances de pilar e a listagem por bitola de uma obra grande, sem o pórtico (PG.70, 24/12/2026).

    PYTHONHASHSEED=0 python tools/bench/lances_pg70.py capturar <raiz do código> <obra.estr> <entrada.pk>
    PYTHONHASHSEED=0 python tools/bench/lances_pg70.py rodar <raiz do código> <entrada.pk> <saida.pk> [processos]
    python tools/bench/lances_pg70.py comparar <a.pk> <b.pk>
    python tools/bench/lances_pg70.py amostra <raiz do código> <entrada.pk> <saida.pk> <de quantos em quantos> [início]

`capturar` roda o global até os esforços dos lances e guarda o projeto e os esforços; `rodar` faz os lances e a LISPIL como o
global (tempo de cada etapa e de cada lance); `amostra` faz um lance a cada k, em ordem de nome, num processo só, para o
perfil (`py-spy record`). `saida.pk` guarda o texto de cada resultado, para o `comparar`. A memória dos lances em disco fica
desligada, para não medir a leitura."""
import os
import pickle
import re
import sys
import time

_ID = re.compile(r" at 0x[0-9a-f]+")


def _texto(x) -> str:
    return _ID.sub("", repr(x))


def _ler(entrada):
    sys.setrecursionlimit(100_000)
    with open(entrada, "rb") as f:
        return pickle.load(f)


def _guardar(saida, textos, tempos):
    with open(saida, "wb") as f:
        pickle.dump({"textos": textos, "tempos": tempos}, f)


def capturar(raiz, obra, entrada):
    sys.setrecursionlimit(100_000)
    from estructo import execucao_global as eg
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(obra)
    edificio = projeto.edificios[0]
    original = pm.esforcos_do_dimensionamento

    def guardar(projeto, edificio, portico=None):
        r = original(projeto, edificio, portico)
        with open(entrada, "wb") as f:
            pickle.dump((projeto, edificio, r, portico[2], portico[3]), f, protocol=5)
        print("entrada guardada", flush=True)
        os._exit(0)
    pm.esforcos_do_dimensionamento = guardar
    r = eg.executar(projeto, edificio, ("formas", "grelhas", "portico", "vigas", "pilares"), lambda a: None, processos=3)
    print("não chegou aos pilares:", r.erros)


_TEMPOS = None


def _cronometrado(nome, original):
    """`original` com o segundo de início e de fim escrito num arquivo por processo (os processos nascem por fork)."""
    def f(*a):
        t = time.time()
        r = original(*a)
        with open(f"{_TEMPOS}.{os.getpid()}", "a", encoding="utf-8") as arq:
            quem = f"{getattr(a[0], 'nome', '')} {a[1]}" if nome == "lance" else getattr(a[0], "nome", "")
            arq.write(f"{nome}\t{quem}\t{t:.2f}\t{time.time():.2f}\n")
        return r
    f.__name__ = f.__qualname__ = original.__name__
    f.__module__ = original.__module__
    return f


def rodar(raiz, entrada, saida, processos="3"):
    import glob
    global _TEMPOS
    from estructo import relatorios_pilares_tqs as rpt
    from estructo.execucao_global import ResultadoGlobal
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares import processamento as pp
    projeto, edificio, (esforcos, avisos, _pd), combs, av = _ler(entrada)
    _TEMPOS = saida + ".tempos"
    dm._dimensionar_no_processo = _cronometrado("lance", dm._dimensionar_no_processo)
    dm._uniformizar_no_processo = _cronometrado("uniformização", dm._uniformizar_no_processo)
    n = int(processos)
    t0 = time.time()
    res = dm.processar_esforcos(projeto, edificio, esforcos, processos=n)
    t1 = time.time()
    print(f"lances {t1 - t0:.0f} s", flush=True)
    r = ResultadoGlobal(("pilares",))
    r.pilares = pp.montar(edificio, res, esforcos, avisos, (None, None, combs, av))
    rpt.lispil_no_global(edificio, r, n)
    print(f"listagem por bitola {time.time() - t1:.0f} s", flush=True)
    textos = {f"pilar {k}": _texto(v) for k, v in res.items()}
    textos.update((f"lispil {k}", _texto(v)) for k, v in r.lispil.items())
    tempos = []
    for a in glob.glob(_TEMPOS + ".*"):
        with open(a, encoding="utf-8") as f:
            for li in f:
                nome, quem, a0, a1 = li.rstrip("\n").split("\t")
                tempos.append((nome, quem, float(a0) - t0, float(a1) - t0))
        os.remove(a)
    _guardar(saida, textos, tempos)
    for nome in ("lance", "uniformização"):
        ts = sorted(((b - a, q) for m, q, a, b in tempos if m == nome), reverse=True)
        print(nome, len(ts), f"soma {sum(t for t, _ in ts):.0f} s; maiores:", [(round(t), q[:24]) for t, q in ts[:12]])
    print(len(textos), "textos")


def amostra(raiz, entrada, saida, passo, inicio="0"):
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.opcoes import opcoes_dos_criterios
    projeto, edificio, (esforcos, _av, _pd), _c, _a = _ler(entrada)
    pilares = {p.id: p for p in edificio.pilares}
    por: dict = {}
    for e in esforcos:
        por.setdefault((e.pilar, e.lance), []).append(e)
    chaves = sorted(por, key=lambda k: (pilares[k[0]].nome, k[1]))[int(inicio)::int(passo)]
    dm._EDIFICIO_DO_PROCESSO = edificio
    textos, tempos, t0 = {}, [], time.time()
    for k in chaves:
        p = pilares[k[0]]
        op = opcoes_dos_criterios(projeto.criterios, edificio.norma, edificio=edificio.id,
                                  pavimento=k[1].partition("#")[0], elemento=p.id)
        t = time.time()
        r = dm._dimensionar_no_processo(p, k[1], por[k], op, None)
        tempos.append(("lance", f"{p.nome} {k[1]}", t - t0, time.time() - t0))
        textos[f"pilar {k}"] = _texto(r)
        arr = getattr(getattr(r, "escolha", None), "arranjo", None)
        print(f"{p.nome:8s} {p.forma:11s} {time.time() - t:6.1f} s  {len(por[k]):5d} esforços  "
              f"{len(getattr(r, 'faixas', ()) or ()):5d} faixas  "
              f"{len(r.escolha.recusados) if arr is not None else -1:3d} recusados  "
              f"{len(r.escolha.resultado.verificadas) if arr is not None else 0} seções", flush=True)
    print(f"{len(chaves)} lances em {time.time() - t0:.1f} s")
    _guardar(saida, textos, tempos)


def comparar(a, b):
    with open(a, "rb") as f, open(b, "rb") as g:
        a, b = pickle.load(f)["textos"], pickle.load(g)["textos"]
    dif = [k for k in a.keys() | b.keys() if a.get(k) != b.get(k)]
    print(f"{len(a)} e {len(b)} textos; {len(dif)} diferentes")
    for k in sorted(dif)[:20]:
        x, y = a.get(k, ""), b.get(k, "")
        i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        print(" ", k, "|", x[max(0, i - 60):i + 60], "|", y[max(0, i - 60):i + 60])


if __name__ == "__main__":
    modo, *args = sys.argv[1:]
    if modo == "comparar":
        comparar(*args)
    else:
        os.environ["ESTRUCTO_MEMORIA_LANCES"] = ""
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
        sys.path.insert(0, args[0])
        {"capturar": capturar, "rodar": rodar, "amostra": amostra}[modo](*args)
        sys.stdout.flush()
        os._exit(0)
