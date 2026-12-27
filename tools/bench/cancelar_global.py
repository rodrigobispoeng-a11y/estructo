"""PRE.10b3: quanto o Cancelar do global demora a voltar, e se o programa consegue encerrar depois.

    python tools/bench/cancelar_global.py [segundos até cancelar] [etapas]

Usa o edifício de `etapas_pre_moldado.py`. Às vezes o Cancelar volta na hora e o programa não encerra (defeito anterior ao PRE.10b3, visto no
Linux em cerca de 1 a cada 4 vezes com 3 s): repita e veja se a última linha sai sem o programa terminar.
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    from estructo import execucao_global as eg
    from tools.bench.etapas_pre_moldado import edificio
    limite, etapas = [float(a) for a in sys.argv[1:]] + [3.0, 2.0][len(sys.argv) - 1:]
    p, e = edificio(3, 2, 4, int(etapas))
    inicio = time.monotonic()
    r = eg.executar(p, e, ("portico", "vigas"), cancelar=lambda: time.monotonic() - inicio > limite, processos=3)
    print(f"cancelado: {r.cancelado}; voltou {time.monotonic() - inicio - limite:.1f} s depois do pedido; agora o programa deve terminar")


if __name__ == "__main__":
    main()
