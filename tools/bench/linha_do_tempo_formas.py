"""GD.31 (24/12/2026): quem faz o quê, e quando, nas fôrmas do «Gerar detalhamento» em processos. Põe marcas de tempo em
`formas_em_processos.py` de um worktree À PARTE (muda o arquivo dele: nunca a pasta em que se trabalha), roda o
`gerar_sem_protensao.py` dele (SEM_PLANTAS=1 SO_FORMAS=1) e escreve uma linha por tarefa: fim (s), processo, tarefa,
duração, CPU e pavimentos; «espera» é o principal parado, com quantas tarefas por acabar.
Uso: python tools/bench/linha_do_tempo_formas.py <worktree à parte> <obra.estr> <saida.estr>"""
import os
import subprocess
import sys

MARCAS = '''from __future__ import annotations
import functools as _ft, os as _os, time as _tt


def _anotar(*a):
    with open(_os.environ["LINHA_DO_TEMPO"], "a", encoding="utf-8") as f:
        f.write(f"{_tt.time():.2f} {_os.getpid()} " + " ".join(map(str, a)) + "\\n")


def _marcar(f):
    @_ft.wraps(f)
    def marcada(*a, **k):
        t, c = _tt.time(), _tt.process_time()
        r = f(*a, **k)
        pavs = [x.pavimento_id[:8] for x in a[1]] if f.__name__ == "_montar_folhas" else []
        _anotar(f.__name__, round(_tt.time() - t, 2), "cpu", round(_tt.process_time() - c, 2), *pavs)
        return r
    return marcada
'''


def marcar(raiz: str) -> None:
    arquivo = os.path.join(raiz, "estructo", "desenho", "formas_em_processos.py")
    with open(arquivo, encoding="utf-8") as f:
        s = f.read()
    if "_marcar" in s:
        return
    s = s.replace("from __future__ import annotations\n", MARCAS, 1)
    for nome in ("_montar_folhas", "_documento_do_corte", "_iniciar", "_executar"):
        assert f"\ndef {nome}(" in s, nome
        s = s.replace(f"\ndef {nome}(", f"\n@_marcar\ndef {nome}(", 1)
    s = s.replace("    wait([t.futuro", "    _anotar('espera', len(faltam)); wait([t.futuro", 1)
    with open(arquivo, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


if __name__ == "__main__":
    raiz, obra, saida = (os.path.abspath(x) for x in sys.argv[1:4])
    if os.path.samefile(raiz, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))):
        sys.exit("use um worktree à parte: este roteiro muda o formas_em_processos.py dele")
    marcar(raiz)
    linha = saida + ".linha.txt"
    if os.path.exists(linha):
        os.remove(linha)
    subprocess.run([sys.executable, os.path.join(raiz, "tools", "bench", "gerar_sem_protensao.py"), raiz, obra, saida],
                   env={**os.environ, "SEM_PLANTAS": "1", "SO_FORMAS": "1", "LINHA_DO_TEMPO": linha}, check=True,
                   stdout=subprocess.DEVNULL)
    with open(linha, encoding="utf-8") as f:
        linhas = [x.split(" ", 1) for x in f.read().splitlines()]
    inicio = float(linhas[0][0])
    for quando, resto in linhas:
        print(f"{float(quando) - inicio:6.1f} {resto}")
