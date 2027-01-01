"""PRE.15a: tempo e aço de igualar a armadura das vigas pré-moldadas de mesma fôrma, sem tela e sem obra.

    PYTHONPATH=<raiz>:<raiz>/tests python tools/bench/medir_igualar_vigas_pre.py [peças] [diagramas por peça]
"""
from __future__ import annotations

import sys
import time
from dataclasses import replace

from test_viga_peca_armadura_pre16c import _edificio, _pecas
from test_viga_peca_unica_pre16c import _dados

from estructo.aplicacoes import viga_pre_moldada_armadura as va
from estructo.aplicacoes import viga_pre_moldada_grupos as vg
from estructo.modelo import Criterio
from estructo.vigas import peca_unica as pv


def main() -> None:
    quantas, diagramas = (int(x) for x in (*sys.argv[1:3], *("40", "20")[len(sys.argv[1:3]):]))
    _p, e = _edificio()
    peca = _pecas(e)[0]
    t = time.perf_counter()
    armadas = []
    for k in range(quantas):
        d = _dados(q=10.0 + 50.0 * k / max(quantas - 1, 1))
        d = replace(d, elu=d.elu * diagramas, freq=d.freq * diagramas)
        armadas.append(va.com_as_alcas(e, replace(peca, nome=f"V{k + 1}"), pv.armar(d), ()))
    print(f"armar {quantas} peças, uma a uma: {time.perf_counter() - t:.2f} s")
    antes = sum(vg.massa(x.armada) for x in armadas)
    for limite in (0.0, 0.10, 0.25, 0.50, 10.0):
        t = time.perf_counter()
        novas = vg.igualar(e, armadas, [Criterio(vg.CRITERIO, limite, "edifício", e.id)])
        kg = sum(vg.massa(x.armada) for x in novas)
        print(f"limite {100 * limite:5.0f} %: {len({va.assinatura(x) for x in novas}):3d} desenhos, aço {100 * (kg / antes - 1):+6.1f} %, "
              f"{time.perf_counter() - t:.2f} s")


if __name__ == "__main__":
    main()
