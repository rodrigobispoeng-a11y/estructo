"""Rigidez à flexão efetiva dos lances de pilar no pórtico do TQS, caso a caso (D-2991; só leitura da pasta ESPACIAL).

Em barra sem carga no vão, EI = (Mi − Mj)·L / (2·Δθ). Quando o valor muda do caso vertical para o de vento, o TQS troca a
inércia do pilar por caso (Modelo VI, D-2080); quando é o mesmo, não troca (Modelo IV, D-2991).

Uso: python tools/bench/rigidez_pilares_por_caso_tqs.py <pasta ESPACIAL> --casos 0,1,7,12 [--x 15,38] [--y 38,61]
Os números dos casos são os índices do FOR0001.RSX a partir de 0.
"""
from __future__ import annotations

import argparse
import statistics
import struct
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from estructo.tqs import portico_rsx as rsx  # noqa: E402


def rigidezes(pasta: Path, casos, fx, fy) -> dict:
    por = rsx.ler_por((pasta / "FOR0001.POR").read_bytes())
    bruto = (pasta / "FOR0001.RSX").read_bytes()
    cab = struct.unpack("<15i", bruto[:60])
    passo = cab[11] + cab[12] + cab[13]
    linha = {n: i for i, n in enumerate(sorted(por.nos))}
    desloc = {c: np.frombuffer(bruto, "<f8", len(por.nos) * 6, 60 + c * passo).reshape(-1, 6) for c in casos}
    esforcos = rsx.ler_rsx(bruto, len(por.barras))
    saida = defaultdict(lambda: defaultdict(list))
    for i, b in enumerate(sorted(por.barras)):
        ni, nj = por.barras[b][:2]
        a, c = por.nos[ni], por.nos[nj]
        if abs(a[0] - c[0]) > 1e-3 or abs(a[1] - c[1]) > 1e-3 or abs(a[2] - c[2]) < 2.0 \
                or not (fx[0] <= a[0] <= fx[1] and fy[0] <= a[1] <= fy[1]):
            continue
        for caso in casos:
            f, giro = esforcos[caso][i], desloc[caso][linha[ni]] - desloc[caso][linha[nj]]
            for eixo in (0, 1):
                if abs(giro[3 + eixo]) > 1e-6:
                    ei = abs((f[4 + eixo] - f[10 + eixo]) / 2 / giro[3 + eixo]) * abs(a[2] - c[2])
                    saida[(round(a[0], 2), round(a[1], 2), "XY"[eixo])][caso].append(ei)
    return saida


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--casos", default="0,1")
    ap.add_argument("--x", default="-1e9,1e9")
    ap.add_argument("--y", default="-1e9,1e9")
    a = ap.parse_args()
    casos = [int(c) for c in a.casos.split(",")]
    fx, fy = (tuple(float(v) for v in t.split(",")) for t in (a.x, a.y))
    print("x;y;giro em torno de;" + ";".join(f"EI caso {c} (mediana dos lances)" for c in casos))
    for (x, y, eixo), por_caso in sorted(rigidezes(a.pasta, casos, fx, fy).items()):
        print(f"{x};{y};{eixo};" + ";".join(f"{statistics.median(por_caso[c]):.0f}" if por_caso.get(c) else "-" for c in casos))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
