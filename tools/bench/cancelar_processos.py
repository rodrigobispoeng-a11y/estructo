"""CN.3: em quantos cancelamentos a linha de controle do `ProcessPoolExecutor` fica presa (e o programa não encerra).

    python tools/bench/cancelar_processos.py [repetições] [antes]

Os processos devolvem resultados grandes sem parar, e cada repetição os encerra num instante diferente. Com `antes`, usa o encerramento anterior
ao CN.3 (sem fechar a fila de resultados), para comparar. Só depende de `estructo.processos_trabalho`: vale no Linux e no Windows.
"""
from __future__ import annotations

import os
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

RESULTADO = 40_000_000                           # bytes: perto do que volta de uma grelha grande


def _grande(_i) -> bytes:
    return bytes(RESULTADO)


def _antes(ex) -> None:
    processos = list(ex._processes.values())
    ex.shutdown(wait=False, cancel_futures=True)
    for p in processos:
        p.terminate()
    for p in processos:
        p.join(5.0)


def main() -> None:
    from estructo.processos_trabalho import encerrar_processos
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    encerrar = _antes if "antes" in sys.argv else encerrar_processos
    presas = 0
    for k in range(n):
        ex = ProcessPoolExecutor(2)
        ex.submit(_grande, 0).result()           # os processos já abriram
        for i in range(60):
            ex.submit(_grande, i)
        linha = ex._executor_manager_thread
        time.sleep(0.05 + 0.007 * k)
        encerrar(ex)
        linha.join(3.0)
        if linha.is_alive():
            presas += 1
            pilha = traceback.extract_stack(sys._current_frames()[linha.ident])[-3:]
            print(f"  presa na repetição {k}: " + " < ".join(f"{q.name}:{q.lineno}" for q in reversed(pilha)), flush=True)
    print(f"{sys.platform}: linha de controle presa em {presas} de {n} cancelamentos", flush=True)
    os._exit(0)                                  # com alguma presa, a saída normal não terminaria


if __name__ == "__main__":
    main()
