"""Do pórtico do Estructo guardado por `portico_estructo_regiao.py` (GUARDAR=…): os momentos dos lances de pilar
entre duas cotas e o momento das vigas nas pontas que chegam a pilares dados, somados nos casos verticais (PP +
Permanente + Variável, kN e kN·m). Par dos casos «- VTN» do TQS (`portico_tqs_no.py`). VI.11d2f, D-2440.

Uso: python tools/bench/portico_estructo_pontas.py <pórtico.pk> <cota de baixo> <cota de cima> [x,y ...]
"""
from __future__ import annotations

import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CASOS = ("PP", "Permanente", "Variável")


def _soma(res, barra_id):
    s = [0.0] * 12
    for c in CASOS:
        e = res[c].esforcos.get(barra_id)
        if e:
            s = [u + v for u, v in zip(s, e)]
    return s


def main(argv: list[str]) -> None:
    with open(argv[0], "rb") as fh:
        snap, res = pickle.load(fh)
    z0, z1 = float(argv[1]), float(argv[2])
    pontos = [tuple(map(float, a.split(","))) for a in argv[3:]]
    print("lances (x, y): My_i Mz_i My_j Mz_j")
    for b in snap.barras:
        if not b.origem or b.origem[0].motivo != "lance_pilar":
            continue
        a, c = snap.no(b.no_i), snap.no(b.no_j)
        if abs(min(a.z, c.z) - z0) < 0.01 and abs(max(a.z, c.z) - z1) < 0.01:
            s = _soma(res, b.id)
            print(f"  ({a.x:.2f}; {a.y:.2f})", " ".join(f"{v:8.2f}" for v in (s[4], s[5], s[10], s[11])))
    for x0, y0 in pontos:
        for b in snap.barras:
            if not b.origem or b.origem[0].motivo != "trecho_viga":
                continue
            a, c = snap.no(b.no_i), snap.no(b.no_j)
            for lado, p, q in (("i", a, c), ("j", c, a)):
                if abs(p.z - z1) < 0.01 and abs(p.x - x0) < 1e-3 and abs(p.y - y0) < 1e-3:
                    s = _soma(res, b.id)
                    m, v = (s[4], s[2]) if lado == "i" else (s[10], s[8])
                    print(f"  viga ({x0:g}; {y0:g}) → ({q.x:.2f}; {q.y:.2f}) My {m:8.1f} Vz {v:8.1f}")


if __name__ == "__main__":
    main(sys.argv[1:])
