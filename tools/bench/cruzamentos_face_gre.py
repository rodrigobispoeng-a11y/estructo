"""Cruzamentos de linhas de laje junto da face dos pilares no .GRE do TQS: com ou sem nó (VI.11z15, D-2339, 16/12/2026).

Para cada apoio G11 do FOR*M.GRE (barra RIGID da face a um nó com mola «E E E»), procura as barras de laje
perpendiculares à linha que chega à face, a até 6 cm além dela, e diz se a linha da face tem nó no cruzamento ou passa
direto, com a seção e o tipo (2 laje, 4 nervura) da barra cruzada. Serve para medir a regra «sem nó junto da face»
(D-1071, D-2308, D-2309, D-2339): na obra-padrão, planta maciça sem nó a até 5 cm; planta nervurada (NERVURA.DAT) com
nó, menos entre faixas da treliçada.

Uso (na pasta do repositório):
    python tools/bench/cruzamentos_face_gre.py <pasta TQS>/<planta>/FOR0004M.GRE [--ate 0.061]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def cruzamentos(gre: str, ate: float = 0.061) -> list[tuple]:
    """[(face (x, y), distância à face, cruzamento (x, y), tem nó, seção cruzada, b, tipo)] do .GRE."""
    from tools.bench import gre_tqs_solver as gs
    nos, _mats, secs, bars, rest, _casos = gs.ler(gre)
    lajes = [(i, j, s) for (i, j, _m, s) in bars.values() if secs[s][10] in (2, 4)]
    saida = set()
    for i, j, _m, s in bars.values():
        if s != 1:
            continue
        for a, c in ((i, j), (j, i)):
            if not (c in rest and a not in rest and rest[c][0] == ["E", "E", "E"]):
                continue
            (ax, ay), (cx, cy) = nos[a], nos[c]
            comp = math.dist(nos[a], nos[c])
            ux, uy = (ax - cx) / comp, (ay - cy) / comp            # da face para dentro da laje
            for i2, j2, s2 in lajes:
                p, q = nos[i2], nos[j2]
                vx, vy = q[0] - p[0], q[1] - p[1]
                if abs(vx * ux + vy * uy) > 1e-6:                 # só as perpendiculares à linha da face
                    continue
                t = (p[0] - ax) * ux + (p[1] - ay) * uy
                if not 1e-3 < t < ate:
                    continue
                x = (ax + t * ux, ay + t * uy)
                lb2 = vx * vx + vy * vy
                sb = ((x[0] - p[0]) * vx + (x[1] - p[1]) * vy) / lb2
                fora = abs((x[0] - p[0]) * vy - (x[1] - p[1]) * vx) / math.sqrt(lb2)
                if fora > 1e-4 or not -1e-6 <= sb <= 1 + 1e-6:
                    continue
                saida.add(((round(ax, 4), round(ay, 4)), round(t, 4), (round(x[0], 4), round(x[1], 4)),
                           sb < 1e-6 or sb > 1 - 1e-6, s2, secs[s2][4], secs[s2][10]))
    return sorted(saida)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("gre")
    ap.add_argument("--ate", type=float, default=0.061)
    a = ap.parse_args()
    for face, t, x, no, s, b, tipo in cruzamentos(a.gre, a.ate):
        print(f"face ({face[0]:.4f}; {face[1]:.4f})  {t * 100:4.1f} cm  cruzamento ({x[0]:.4f}; {x[1]:.4f})  "
              f"{'nó' if no else 'sem nó':6s}  seção {s} b {b:.3f} tipo {tipo}")


if __name__ == "__main__":
    main()
