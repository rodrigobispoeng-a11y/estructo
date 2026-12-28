"""Barras do pórtico do TQS (FOR0001.POR e .RSX) e do Estructo perto de um ponto da planta (VI.11j2, 26/12/2026).

Serve para achar, numa diferença de esforços, o que cada programa tem ali: lances, trechos rígidos e esforços do caso.

Uso: python tools/bench/barras_perto_do_ponto_por.py <pasta do edifício> <projeto.pkl> <x> <y> <raio> <z> [caso do TQS = 6]
`projeto.pkl`: pickle cuja tupla começa por (projeto, edifício). Só lê; a saída fica fora do repositório.
"""
from __future__ import annotations

import math
import os
import pickle
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main(pasta, pk, x, y, raio, z, caso=6):
    from estructo.analitico import portico
    from estructo.tqs import portico_rsx as pr

    def perto(p):
        return math.dist(p[:2], (x, y)) <= raio and abs(p[2] - z) < 0.75
    base = os.path.join(pasta, "ESPACIAL", "FOR0001")
    por = pr.ler_por(Path(base + ".POR").read_bytes())
    rsx = pr.ler_rsx(base + ".RSX", len(por.barras))
    for b, (i, j) in por.barras.items():
        if perto(por.nos[i]) or perto(por.nos[j]):
            print("TQS", b, i, j, [round(v, 2) for v in (*por.nos[i], *por.nos[j])],
                  "kN, kN·m", [round(9.80665 * float(v), 1) for v in rsx[caso - 1][b - 1]])
    projeto, edificio = pickle.loads(Path(pk).read_bytes())[:2]
    nomes = {e.id: e.nome for e in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas))}
    snap = portico.gerar(projeto, edificio)
    nos = {n.id: (n.x, n.y, n.z) for n in snap.nos}
    for b in snap.barras:
        a, c = nos[b.no_i], nos[b.no_j]
        if perto(a) or perto(c):
            o = b.origem[0]
            print("Estructo", b.tipo, nomes.get(o.elemento_id), o.papel, o.motivo, [round(v, 2) for v in (*a, *c)])


if __name__ == "__main__":
    if len(sys.argv) not in (7, 8):
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], *map(float, sys.argv[3:7]), *map(int, sys.argv[7:8]))
