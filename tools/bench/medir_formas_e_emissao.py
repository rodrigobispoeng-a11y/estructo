"""GD.23/EM.25: numa cópia da obra, a 1ª geração das folhas de fôrmas e dos cortes e as duas emissões seguintes (a 1ª e a
repetida), contra a meta de 0,3 s por folha. Vale no Windows e no Linux (lá, com `xvfb-run -a`).

    medir_formas_e_emissao.py <raiz do repo> <obra.estr> <pasta de trabalho>

A obra só é lida; tudo é gravado na pasta de trabalho. No Windows, `pip install psutil` numa pasta do PYTHONPATH dá também
a memória. Não medir com outro trabalho pesado na máquina: o roteiro mostra a CPU e a memória livres antes de começar."""
import json
import os
import subprocess
import sys

META_S_POR_FOLHA = 0.3


def rodar(raiz, roteiro, *args, **ambiente) -> str:
    env = {**os.environ, "PYTHONHASHSEED": "0", "PYTHONUTF8": "1", **ambiente}
    r = subprocess.run([sys.executable, os.path.join(raiz, "tools", "bench", roteiro), raiz, *args], env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit(f"{roteiro} falhou ({r.returncode}):\n{r.stdout[-3000:]}")
    return r.stdout


if __name__ == "__main__":
    raiz, obra, pasta = (os.path.abspath(x) for x in sys.argv[1:4])
    os.makedirs(pasta, exist_ok=True)
    try:
        import psutil
        print(f"antes: CPU ocupada {psutil.cpu_percent(2):.0f} %, memória livre "
              f"{psutil.virtual_memory().available / 2**30:.1f} GB", flush=True)
    except ImportError:
        print("sem psutil: a memória não sai", flush=True)
    gerada = os.path.join(pasta, "gerada.estr")
    texto = rodar(raiz, "gerar_sem_protensao.py", obra, gerada, SEM_PLANTAS="1", SO_FORMAS="1",
                  QT_QPA_PLATFORM="offscreen")
    print("fôrmas e cortes, 1ª vez:", next(x for x in texto.splitlines() if x.startswith("gerar ")).split()[1], "s", flush=True)
    texto = rodar(raiz, "medir_emissao_processos.py", gerada, os.path.join(pasta, "saida"), DUAS="1", SEM_TRAVA="1",
                  SEM_PERSP="1")
    primeira, segunda = [json.loads(x) for x in texto.splitlines() if x.startswith("{")][:2]
    n = segunda["folhas"]
    for nome, s, r in (("1ª emissão", primeira["primeira_s"], primeira), ("repetida", segunda["s"], segunda)):
        print(f"{nome}: {s:.1f} s, {n} folhas, {s / n:.2f} s por folha "
              f"({'na meta' if s / n <= META_S_POR_FOLHA else 'fora da meta'}); pico {r['pico_mb']} MB, início "
              f"{r['rss_inicio_mb']} MB, {segunda['processos']} processos", flush=True)
