"""Memória de um comando e de todos os processos dele, por amostra (PG.57, 23/12/2026), para achar o pico do global.

    python tools/bench/memoria_processos.py <saida.csv> [--passo 1.0] [--teto 13500] -- <comando...>

No Linux soma o PSS (a memória partilhada pelo fork conta uma vez só); no Windows, o «private bytes» de cada processo
(precisa do psutil). PG.67: o «private bytes» conta também o que se reserva e nunca se usa (a SuperLU reserva 3,4 GB para o
fator do pórtico da OBRA-7 e usa 0,5), por isso no Windows sai também o pico do working set. Cada linha: segundos, total em MB, livre no sistema em MB e `pid=MB` de cada processo. Ao fim,
imprime o pico, quando foi e quem o compunha. `--teto` (MB) encerra o comando que passar dele, antes de o sistema matar
outra coisa. Com LINHA_DO_TEMPO (tools/bench/linha_do_tempo) no ambiente, os pids e os segundos se casam."""
import argparse
import os
import signal
import subprocess
import sys
import time


def _arvore_linux(raiz: int) -> dict[int, float]:
    pais = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat", encoding="ascii", errors="replace") as f:
                    pais[int(d)] = int(f.read().rsplit(")", 1)[1].split()[1])
            except (OSError, IndexError, ValueError):
                pass
    dentro = {raiz}
    mudou = True
    while mudou:
        novos = {p for p, pai in pais.items() if pai in dentro} - dentro
        dentro |= novos
        mudou = bool(novos)
    saida = {}
    for p in dentro:
        try:
            with open(f"/proc/{p}/smaps_rollup", encoding="ascii") as f:
                saida[p] = next((int(li.split()[1]) / 1024 for li in f if li.startswith("Pss:")), 0.0)
        except (OSError, ValueError):
            pass
    return saida


EM_USO = [0.0]                   # PG.67, Windows: o maior working set somado


def _arvore_psutil(raiz: int) -> dict[int, float]:
    import psutil
    saida, em_uso = {}, 0.0
    try:
        principal = psutil.Process(raiz)
        for p in [principal, *principal.children(recursive=True)]:
            try:
                m = p.memory_info()
                saida[p.pid] = m.private / 2**20
                em_uso += m.rss / 2**20
            except (psutil.Error, AttributeError):
                pass
    except psutil.Error:
        pass
    EM_USO[0] = max(EM_USO[0], em_uso)
    return saida


def _livre() -> float:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from estructo.processos_trabalho import memoria_livre_mb
    return memoria_livre_mb() or 0.0


def main() -> int:
    corte = sys.argv.index("--")
    a = argparse.ArgumentParser()
    a.add_argument("saida")
    a.add_argument("--passo", type=float, default=1.0)
    a.add_argument("--teto", type=float, default=0.0)
    a = a.parse_args(sys.argv[1:corte])
    ler = _arvore_linux if sys.platform.startswith("linux") else _arvore_psutil
    env = dict(os.environ)
    t0 = time.time()
    env.setdefault("LINHA_DO_TEMPO_T0", repr(t0))
    proc = subprocess.Popen(sys.argv[corte + 1:], env=env, start_new_session=sys.platform != "win32")
    pico, menor_livre = (0.0, 0.0, {}), float("inf")
    with open(a.saida, "w", encoding="utf-8") as f:
        while proc.poll() is None:
            m, livre, t = ler(proc.pid), _livre(), time.time() - t0
            total = sum(m.values())
            menor_livre = min(menor_livre, livre)
            if total > pico[0]:
                pico = (total, t, m)
            f.write(f"{t:.1f},{total:.0f},{livre:.0f}," + " ".join(f"{p}={v:.0f}" for p, v in sorted(m.items())) + "\n")
            f.flush()
            if a.teto and total > a.teto:
                print(f"PASSOU DO TETO de {a.teto:.0f} MB em {t:.0f} s: encerrado", flush=True)
                if sys.platform == "win32":
                    for p in m:
                        subprocess.run(["taskkill", "/F", "/PID", str(p)], capture_output=True)
                else:
                    os.killpg(proc.pid, signal.SIGKILL)
                break
            time.sleep(a.passo)
    codigo = proc.wait()
    print(f"pico {pico[0]:.0f} MB aos {pico[1]:.0f} s; menor memória livre {menor_livre:.0f} MB; fim {time.time() - t0:.0f} s; "
          f"código {codigo}")
    if EM_USO[0]:
        print(f"pico em uso (working set, com as bibliotecas contadas em cada processo) {EM_USO[0]:.0f} MB")
    print("no pico: " + ", ".join(f"{p}={v:.0f}" for p, v in sorted(pico[2].items(), key=lambda x: -x[1]) if v >= 20))
    return codigo


if __name__ == "__main__":
    sys.exit(main())
