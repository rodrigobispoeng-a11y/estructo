"""Comprimento do negativo de cada linha da malha sobre as vigas comuns, no FOR####M.WOD do TQS, ao lado do comprimento
gravado nas FAN (D-2468; só leitura). Duas leituras: até o primeiro nó sem tração em cima, a partir do eixo («seguido»), e
até o último nó com tração na metade da laje («último»). Imprime também o limite C̄·(1 + %C2) de cada leitura.

Uso: python tools/bench/comprimentos_negativos_tqs.py <pasta da planta no TQS> <faixas.csv> --planta Cobertura --laje 7,8
     [--caso 5] [--pc1 0.5] [--pc2 0.2]
"""
from __future__ import annotations

import argparse
import csv
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def _seguido(pontos) -> float:
    antes = 0.0
    for dist, m in pontos:
        if m <= 0 and dist > 0.02:
            return antes
        antes = dist
    return antes


def main(argv=None) -> int:
    from estructo.tqs.rsx_grelha import ler_grelha_tqs
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("faixas")
    ap.add_argument("--planta", required=True)
    ap.add_argument("--laje", required=True)
    ap.add_argument("--caso", type=int, default=5)
    ap.add_argument("--pc1", type=float, default=0.5)
    ap.add_argument("--pc2", type=float, default=0.2)
    a = ap.parse_args(argv)
    laje = {int(v) for v in a.laje.split(",")}
    wod = next(Path(a.pasta).glob("FOR*M.WOD"))
    topo = ler_grelha_tqs(str(wod.with_suffix(".RSX")), str(wod.with_suffix(".GRE"))).topologia
    dados, n = wod.read_bytes(), len(topo.barras)
    apoios = defaultdict(list)
    with open(a.faixas, encoding="utf-8-sig") as arq:
        for r in csv.DictReader(arq, delimiter=";"):
            if r["planta"] == a.planta and r["sinal"] == "-" and len(r["lajes"].split()) == 2:
                em_x = r["dir"].upper() == "X"
                v = float(r["y_meio" if em_x else "x_meio"]) / 100
                u = float(r["x_meio" if em_x else "y_meio"]) / 100
                apoios[r["lajes"], em_x].append((v, float(r["largura"]) / 100, float(r["comprimento"]) / 100, u))
    for (lajes, em_x), zonas in apoios.items():
        zonas.sort()
        eixo = 5.0 * round(sorted(z[3] for z in zonas)[len(zonas) // 2] / 5.0)      # vigas da EST-OP-LAJES a cada 5 m
        linhas: dict = defaultdict(lambda: ({}, {}))
        for i, b in topo.barras.items():
            if b.secao not in laje:
                continue
            p, q = topo.nos[b.no_i], topo.nos[b.no_f]
            if not em_x:
                p, q = p[::-1], q[::-1]
            if abs(p[1] - q[1]) > 1e-6 or not zonas[0][0] - zonas[0][1] < p[1] < zonas[-1][0] + zonas[-1][1]:
                continue
            w = struct.unpack_from("<4d", dados, 20 + 32 * (a.caso * n + i - 1))
            s = 1 if q[0] > p[0] else -1
            # em cima: o maior dos dois sinais de torção gravados em cada ponta
            for x, m in ((p[0], max(-s * w[0], -s * w[2])), (q[0], max(s * w[1], s * w[3]))):
                d = round(abs(x - eixo), 3)
                if d <= 2.5 + 1e-6:
                    lado = linhas[round(p[1], 3)][0 if x < eixo or (x == eixo and max(p[0], q[0]) <= eixo) else 1]
                    lado[d] = max(lado.get(d, m), m)
        print(f"{lajes} {'X' if em_x else 'Y'}  gravados: " + " ".join(f"{v - l / 2:.2f}..{v + l / 2:.2f}={c:.2f}" for v, l, c, _u in zonas))
        for nome, f in (("seguido", _seguido), ("último", lambda ps: max((d for d, m in ps if m > 0), default=0.0))):
            cs = {k: sum(f(sorted(x.items())) for x in linhas[k]) for k in sorted(linhas)}
            lim = max(a.pc1 * max(cs.values()), sum(cs.values()) / len(cs)) * (1 + a.pc2)
            print(f"   {nome:8} limite {lim:.2f}  " + " ".join(f"{k:g}:{c:.2f}{'*' if c > lim else ''}" for k, c in cs.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
