"""Pontas plastificadas de um .GRE do TQS: divisor da inércia das barras curtas (VI.11z32, D-2360, 19/12/2026).

Para cada barra de até 1,5 cm com a inércia gravada na seção (I ≠ 0), o divisor b·h³/12 ÷ I, a seção (b, h) e o que há
além da ponta (barra rígida até uma mola G11 do pilar ou nada, ponta sobre a viga). Conta por tipo. Foi assim que a
faixa de borda da treliçada saiu com I/200 (e não I/20 da D-1057) no FOR0004M.GRE da obra-padrão.

Uso (na pasta do repositório):
    python tools/bench/pontas_plastificadas_gre.py <FOR*M.GRE> [...]
Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import collections
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    from tools.bench import gre_tqs_solver as gs
    for f in sys.argv[1:]:
        nos, _mats, secs, bars, rest, _casos = gs.ler(f)
        adj = collections.defaultdict(list)
        for k, (i, j, _m, _s) in bars.items():
            adj[i].append(k)
            adj[j].append(k)
        cont = collections.Counter()
        for k, (i, j, _m, s) in bars.items():
            sec = secs[s]
            if sec[0] == 0 or s == 1 or math.dist(nos[i], nos[j]) > 0.0151:
                continue
            h, b = sec[3], sec[4]
            alem = []
            for n in (i, j):
                for kk in adj[n]:
                    if kk != k and bars[kk][3] == 1:
                        o = bars[kk][0] if bars[kk][1] == n else bars[kk][1]
                        alem.append("rígida até mola" if o in rest else "rígida")
            cont[(round(b * h ** 3 / 12 / sec[0]), round(b, 4), round(h, 4), tuple(sorted(alem)))] += 1
        print(f)
        for (div, b, h, alem), n in sorted(cont.items()):
            print(f"  divisor {div:4d}  b {b:.4f}  h {h:.4f}  {', '.join(alem) or 'sem rígida (sobre viga)':24s} {n}")


if __name__ == "__main__":
    main()
