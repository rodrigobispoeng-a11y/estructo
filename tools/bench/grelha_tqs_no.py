"""Nós de um .GRE do TQS (grelha ou superelemento do Modelo VI, FOR<nnnn>MSE.GRE) perto de um ponto (x, y) e as barras
ligadas a eles (material, seção e os campos extras: offsets, inércias próprias da ligação P1 de seção tipo 7); com o
.RSX, também os esforços de um caso (Mx, My, Fz nas duas pontas, tf e tf·m). VI.11d2f, D-2440.

Uso (na pasta do repositório; a pasta do TQS só é lida):
    python tools/bench/grelha_tqs_no.py <arquivo .GRE> x y [raio = 0,2 m] [--rsx <arquivo .RSX> --caso N (1-based)]
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("gre")
    ap.add_argument("x", type=float)
    ap.add_argument("y", type=float)
    ap.add_argument("raio", type=float, nargs="?", default=0.2)
    ap.add_argument("--rsx")
    ap.add_argument("--caso", type=int, default=1)
    a = ap.parse_args(argv)
    linhas = Path(a.gre).read_text(encoding="latin-1").splitlines()
    i = next(k for k, t in enumerate(linhas) if t.startswith("NOS"))
    nos = {}
    for t in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]:
        p = t.split()
        nos[int(p[0])] = (float(p[1]), float(p[2]))
    caso = None
    if a.rsx:
        from estructo.tqs import rsx_grelha as rg
        caso = rg.ler_rsx(a.rsx).casos[a.caso - 1]
    perto = {k for k, (x, y) in nos.items() if math.hypot(x - a.x, y - a.y) <= a.raio}
    for k in sorted(perto):
        print("nó", k, nos[k])
    j = next(k for k, t in enumerate(linhas) if t.startswith("BARRAS"))
    for t in linhas[j + 1:j + 1 + int(linhas[j].split()[1])]:
        p = t.split()
        n0, n1 = int(p[1]), int(p[2])
        if n0 in perto or n1 in perto:
            txt = ""
            if caso is not None:
                e = caso.barras[int(p[0]) - 1]
                txt = "  esf " + " ".join(f"{v:8.3f}" for v in (e.mx_i, e.my_i, e.fz_i, e.mx_f, e.my_f, e.fz_f))
            print(f"  barra {p[0]} {n0}{nos[n0]} → {n1}{nos[n1]} material {p[3]} seção {p[4]} | {' '.join(p[5:])}{txt}")


if __name__ == "__main__":
    main(sys.argv[1:])
