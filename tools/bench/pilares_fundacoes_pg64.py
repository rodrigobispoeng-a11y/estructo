"""Os pilares e as fundações do global de uma obra grande, com o resto lido de um global anterior (PG.64, 24/12/2026).

    PYTHONHASHSEED=0 python tools/bench/pilares_fundacoes_pg64.py rodar <raiz do código> <obra.estr> <pasta> <saida.pk>
    python tools/bench/pilares_fundacoes_pg64.py comparar <a.pk> <b.pk>

Na 1ª vez roda o global até as fundações e deixa em `pasta` o pórtico e as vigas; nas seguintes os lê dali, seja qual
for a versão do código, e refaz os pilares, a listagem por bitola e as fundações. Escreve o segundo de cada passo com a
memória do processo principal, e guarda em `saida.pk` o texto de cada resultado, para comparar dois ramos. `PROCESSOS`
(padrão 3) no ambiente. `SO=pilares|fundacoes` corta o plano. Rodar sob o `memoria_processos.py` para o pico da árvore."""
import os
import pickle
import re
import sys
import time

_ID = re.compile(r" at 0x[0-9a-f]+")


def _rss() -> str:
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            d = dict(li.split(":", 1) for li in f if li.startswith(("VmRSS", "VmHWM")))
        return " ".join(f"{k} {int(v.split()[0]) // 1024} MB" for k, v in sorted(d.items()))
    except OSError:
        return ""


def rodar(raiz, obra, pasta, saida):
    t0 = time.time()

    def nota(texto):
        print(f"{time.time() - t0:7.1f} s  {_rss()}  {texto}", flush=True)
    from estructo import execucao_global as eg
    from estructo import memoria_global as mg
    from estructo.modelo import arquivo
    os.makedirs(pasta, exist_ok=True)
    f_portico, f_vigas = os.path.join(pasta, "portico.pk"), os.path.join(pasta, "vigas.pk")
    if os.path.exists(f_portico) and os.path.exists(f_vigas):
        mg.ler_portico = lambda k: (f_portico, mg.reler_portico(f_portico))

        def ler_vigas(k):
            with open(f_vigas, "rb") as f:
                return pickle.load(f)
        mg.ler_vigas = ler_vigas
    else:
        soltar = eg._soltar_portico

        def soltar_e_guardar(portico, caminho):
            if caminho and os.path.exists(caminho) and not os.path.exists(f_portico):
                os.link(caminho, f_portico)
            return soltar(portico, caminho)
        eg._soltar_portico = soltar_e_guardar

        def gravar_vigas(k, vigas, erros=None):
            with open(f_vigas + ".tmp", "wb") as f:
                pickle.dump((vigas, erros or {}), f, pickle.HIGHEST_PROTOCOL)
            os.replace(f_vigas + ".tmp", f_vigas)
        mg.gravar_vigas = gravar_vigas
    mg.gravar_portico_do_arquivo = lambda *a: False
    projeto = arquivo.abrir(obra)
    edificio = projeto.edificios[0]
    nota("obra aberta")
    vistos = {}

    def aviso(a):
        if vistos.get(a.passo) != (a.texto[:12], a.estado):
            vistos[a.passo] = (a.texto[:12], a.estado)
            nota(f"{a.passo}: {a.texto[:110]}")
    grupos = ("formas", "grelhas", "portico", "vigas", "pilares", "fundacoes")
    if os.environ.get("SO"):
        grupos = tuple(g for g in grupos if g not in ("pilares", "fundacoes") or g == os.environ["SO"])
    r = eg.executar(projeto, edificio, grupos, aviso, processos=int(os.environ.get("PROCESSOS", "3")))
    nota("fim; erros: " + repr({k: v[:200] for k, v in r.erros.items()}))
    textos = {}
    if r.pilares is not None:
        for k, v in r.pilares.resultados.items():
            textos[f"pilar {k}"] = repr(v)
        textos["avisos dos pilares"] = repr(r.pilares.avisos)
    textos.update((f"lispil {k}", repr(v)) for k, v in r.lispil.items())
    for nome in ("sapatas", "blocos", "brocas"):
        proc = getattr(r, nome, None)
        for i, item in enumerate(getattr(proc, nome, {}).values() if proc is not None else ()):
            textos[f"{nome} {i} {getattr(item, 'nome', '')}"] = repr(item)
        if proc is not None:
            textos[f"avisos de {nome}"] = repr(getattr(proc, "avisos", None))
    with open(saida, "wb") as f:
        pickle.dump({k: _ID.sub("", v) for k, v in textos.items()}, f)
    print({k: round(v) for k, v in r.duracao.items()}, len(textos), "textos")


def comparar(a, b):
    with open(a, "rb") as f, open(b, "rb") as g:
        a, b = pickle.load(f), pickle.load(g)
    dif = [k for k in a.keys() | b.keys() if a.get(k) != b.get(k)]
    print(f"{len(a)} e {len(b)} textos; {len(dif)} diferentes")
    for k in sorted(dif)[:20]:
        x, y = a.get(k, ""), b.get(k, "")
        i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        print(" ", k, "|", x[max(0, i - 60):i + 60], "|", y[max(0, i - 60):i + 60])


if __name__ == "__main__":
    if sys.argv[1] == "comparar":
        comparar(*sys.argv[2:4])
    else:
        sys.path.insert(0, sys.argv[2])
        os.chdir(sys.argv[2])
        rodar(*sys.argv[2:6])
        sys.stdout.flush()
        os._exit(0)                    # a saída do PySide6 e dos processos não interessa à medida
