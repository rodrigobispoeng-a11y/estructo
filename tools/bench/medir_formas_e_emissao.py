"""GD.23/EM.25: numa cópia da obra, a 1ª geração das folhas de fôrmas e dos cortes e as duas emissões seguintes (a 1ª e a
repetida), contra a meta de 0,3 s por folha. Vale no Windows e no Linux (lá, com `xvfb-run -a`).

    medir_formas_e_emissao.py <raiz do repo> <obra.estr> <pasta de trabalho>

A obra só é lida; tudo é gravado na pasta de trabalho. No Windows, `pip install psutil` numa pasta do PYTHONPATH dá também
a memória. No fim sai o que cada processo fez em cada emissão (`linha_do_tempo`). Não medir com outro trabalho pesado na máquina: o roteiro mostra a CPU e a memória livres antes de começar."""
import json
import os
import subprocess
import sys

META_S_POR_FOLHA = 0.3


def rodar(raiz, roteiro, pronto, *args, **ambiente) -> str:
    """A saída do roteiro. Vale a que traz a linha `pronto`, mesmo com erro depois dela: no Windows, o Qt derruba o
    processo ao encerrar (`os._exit`), com tudo já gravado."""
    env = {**os.environ, "PYTHONHASHSEED": "0", "PYTHONUTF8": "1", **ambiente}
    r = subprocess.run([sys.executable, os.path.join(raiz, "tools", "bench", roteiro), raiz, *args], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    if not any(x.startswith(pronto) for x in r.stdout.splitlines()):
        sys.exit(f"{roteiro} falhou ({r.returncode}):\n{r.stdout[-3000:]}")
    return r.stdout


def resumo_da_linha(arquivo) -> None:
    """Por emissão: quando cada processo começou, ficou pronto e acabou a última folha, e o tempo somado por função."""
    abertas, emissoes = {}, []
    for texto in open(arquivo, encoding="utf-8"):
        partes = texto.split()
        if len(partes) < 4 or partes[2] not in "+-":    # dois processos escreveram ao mesmo tempo (Windows)
            continue
        t, pid, sinal, nome, *resto = partes
        t = float(t)
        if nome == "emitir":
            if sinal == "+":
                emissoes.append({"t0": t, "principal": pid, "pids": {}, "soma": {}, "folhas": []})
            else:
                emissoes[-1]["fim"] = t
            continue
        if not emissoes:
            continue
        e = emissoes[-1]
        p = e["pids"].setdefault(pid, {})
        if nome == "python":
            p["python"] = t - e["t0"]
        elif sinal == "+":
            abertas[pid, nome] = t
        elif (pid, nome) in abertas:
            d = t - abertas.pop((pid, nome))
            soma = e["soma"].setdefault(nome, [0.0, 0])
            soma[0] += d
            soma[1] += 1
            p["pronto" if nome == "_iniciar_processo" else "fim"] = t - e["t0"]
            if nome in ("_gravar_no_processo", "_gravar_aqui"):
                p["folhas"] = p.get("folhas", 0) + 1
                e["folhas"].append((d, resto[0] if resto else ""))
    for k, e in enumerate(emissoes, 1):
        print(f"emissão {k}: {e.get('fim', e['t0']) - e['t0']:.2f} s")
        for pid, p in e["pids"].items():
            print("  principal" if pid == e["principal"] else "  processo ",
                  ", ".join(f"{n} {v:.2f}" if isinstance(v, float) else f"{n} {v}" for n, v in p.items()))
        print("  somas:", ", ".join(f"{n} {s:.2f} s em {q}" for n, (s, q) in
                                     sorted(e["soma"].items(), key=lambda x: -x[1][0])))
        print("  folhas mais lentas:", ", ".join(f"{n} {d:.2f}" for d, n in sorted(e["folhas"], reverse=True)[:6]))


if __name__ == "__main__":
    raiz, obra, pasta = (os.path.abspath(x) for x in sys.argv[1:4])
    os.makedirs(pasta, exist_ok=True)
    # a mesma tela nas duas partes: a fonte do aplicativo muda com ela e entra na marca dos desenhos (EM.25); com
    # telas diferentes, a 1ª emissão refaria todos
    tela = {"QT_QPA_PLATFORM": "windows" if sys.platform == "win32" else "xcb"}
    linha = os.path.join(pasta, "linha.txt")
    if os.path.exists(linha):
        os.remove(linha)
    try:
        import psutil
        print(f"antes: CPU ocupada {psutil.cpu_percent(2):.0f} %, memória livre "
              f"{psutil.virtual_memory().available / 2**30:.1f} GB", flush=True)
    except ImportError:
        print("sem psutil: a memória não sai", flush=True)
    gerada = os.path.join(pasta, "gerada.estr")
    texto = rodar(raiz, "gerar_sem_protensao.py", "salvo", obra, gerada, SEM_PLANTAS="1", SO_FORMAS="1", **tela)
    print("fôrmas e cortes, 1ª vez:", next(x for x in texto.splitlines() if x.startswith("gerar ")).split()[1], "s", flush=True)
    texto = rodar(raiz, "medir_emissao_processos.py", '{"folhas"', gerada, os.path.join(pasta, "saida"), DUAS="1",
                  SEM_TRAVA="1", SEM_PERSP="1", LINHA_DO_TEMPO=linha,
                  PYTHONPATH=os.pathsep.join(x for x in (os.path.join(raiz, "tools", "bench", "linha_do_tempo"),
                                                         os.environ.get("PYTHONPATH")) if x), **tela)
    primeira, segunda = [json.loads(x) for x in texto.splitlines() if x.startswith("{")][:2]
    n = segunda["folhas"]
    for nome, s, r in (("1ª emissão", primeira["primeira_s"], primeira), ("repetida", segunda["s"], segunda)):
        print(f"{nome}: {s:.1f} s, {n} folhas, {s / n:.2f} s por folha "
              f"({'na meta' if s / n <= META_S_POR_FOLHA else 'fora da meta'}); pico {r['pico_mb']} MB, início "
              f"{r['rss_inicio_mb']} MB, {segunda['processos']} processos", flush=True)
    resumo_da_linha(linha)
