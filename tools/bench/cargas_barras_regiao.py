"""Cargas distribuídas das barras da grelha numa região: .GRE do TQS × Estructo, barra a barra (VI.11z11, 15/12/2026).

Para cada barra do FOR*M.GRE da planta com o meio dentro do retângulo [x0, x1] × [y0, y1] (m): seção (b, h), tipo
(viga/laje), comprimento, q do TQS (FUZLL, tf/m) e q do Estructo na mesma posição (barra colinear que contém o meio,
`gre_tqs_solver.cargas_do_estructo`); no fim, a soma q·L das duas. Serve para achar a regra de carga de uma laje
(ex.: obra-padrão, Piso 2, nervurada L9 junto do P5).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/cargas_barras_regiao.py <pasta TQS> "Piso 2" 15 20 0 5 [--caso PP --nc 2] [--so-laje]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    from tools.bench import gre_tqs_solver as gs
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("caixa", nargs=4, type=float, metavar=("X0", "X1", "Y0", "Y1"))
    ap.add_argument("--caso", default="PP", help="caso do Estructo")
    ap.add_argument("--nc", type=int, default=2, help="caso do .GRE (NC)")
    ap.add_argument("--so-laje", action="store_true")
    a = ap.parse_args()
    gre = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.GRE")))[0]
    g = gs.Grelha(gre)
    x0, x1, y0, y1 = a.caixa
    base = {}
    for bid, (ni, nf, _m, s) in g.bars.items():
        pi, pf = g.nos[ni], g.nos[nf]
        mx, my = (pi[0] + pf[0]) / 2, (pi[1] + pf[1]) / 2
        if x0 <= mx <= x1 and y0 <= my <= y1 and (not a.so_laje or g.secs[s][10] != 1):
            base[bid] = g.casos[a.nc - 1].get(bid, 0.0)
    est = gs.cargas_do_estructo(g, a.pasta, a.planta, a.caso, {k: float("nan") for k in base})
    st = se = 0.0
    for bid in sorted(base, key=lambda k: (g.nos[g.bars[k][0]][1], g.nos[g.bars[k][0]][0])):
        ni, nf, _m, s = g.bars[bid]
        pi, pf = g.nos[ni], g.nos[nf]
        L = math.dist(pi, pf)
        b, h = g.secs[s][3], g.secs[s][4]
        qt, qe = base[bid], est[bid]
        st += qt * L
        se += 0.0 if math.isnan(qe) else qe * L
        print(f"barra {bid:5d} { {1: "viga", 2: "laje", 4: "nerv"}.get(g.secs[s][10], "?") } sec {s:2d} b {b:.3f} h {h:.3f} "
              f"({pi[0]:7.3f}; {pi[1]:6.3f}) → ({pf[0]:7.3f}; {pf[1]:6.3f}) L {L:5.3f}  q TQS {qt:8.4f}  "
              f"Estructo {qe:8.4f}")
    print(f"Σ q·L: TQS {st:.4f} tf  Estructo {se:.4f} tf")


if __name__ == "__main__":
    main()
