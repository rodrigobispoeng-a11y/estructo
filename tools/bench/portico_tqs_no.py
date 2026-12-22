"""Nós do pórtico do TQS perto de um ponto (x, y, z): deslocamentos (mm, mrad) e as barras ligadas a eles com os 12
esforços das pontas (tf, tf·m, eixos locais), num caso do FOR<nnnn>.RSX (VI.11d2f, D-2440).

Mostra os nós coincidentes (nó da viga × nó do pilar) e o «cotovelo» da P1 perpendicular das vigas só do pórtico.

Uso (na pasta do repositório; a pasta do TQS só é lida):
    python tools/bench/portico_tqs_no.py <pasta do edifício TQS> <caso 1-based> x y z [raio = 0,45 m]
"""
from __future__ import annotations

import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main(argv: list[str]) -> None:
    from estructo.tqs import portico_rsx as pr
    pasta, caso = argv[0], int(argv[1])
    x0, y0, z0 = map(float, argv[2:5])
    raio = float(argv[5]) if len(argv) > 5 else 0.45
    por_p, rsx_p, bar_p = pr.arquivos(pasta)
    por = pr.ler_por(por_p.read_bytes())
    tipos = pr.ler_tipos(bar_p.read_bytes()) if bar_p else {}
    d = rsx_p.read_bytes()
    h = struct.unpack_from("<15i", d, 0)
    nn, nb, na = h[1], h[2], h[4]
    o = 60 + (caso - 1) * (nn * 48 + nb * 96 + na * 48)          # bloco do caso: nós (6 doubles), barras, apoios
    esf = pr.ler_rsx(rsx_p, len(por.barras))[caso - 1]
    perto = {n for n, (x, y, z) in por.nos.items() if math.hypot(x - x0, y - y0) <= raio and abs(z - z0) < 0.01}
    for n in sorted(perto):
        v = struct.unpack_from("<6d", d, o + (n - 1) * 48)
        print("nó", n, por.nos[n], " ".join(f"{q * 1000:8.3f}" for q in v))
    for b, (ni, nj) in sorted(por.barras.items()):
        if ni in perto or nj in perto:
            print(f"  {b:5d} {tipos.get(b, '?')} {ni}{por.nos[ni]} → {nj}{por.nos[nj]}  "
                  + " ".join(f"{q:7.3f}" for q in esf[b - 1]))


if __name__ == "__main__":
    main(sys.argv[1:])
