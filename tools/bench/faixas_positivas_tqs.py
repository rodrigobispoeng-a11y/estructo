"""Confere a regra das faixas positivas maciças do TQS (D-2464) contra a grelha do próprio TQS: em cada faixa FAP, o pico
de Wood-Armer de cada linha (FOR####M.WOD, caso da soma CARACTERÍSTICA: não dividir por 1,4), o Md,mín como piso, a média
ponderada e M̄ = maior(%M1·Mmáx; média), ao lado do Mk gravado. Só leitura.

Uso: python tools/bench/faixas_positivas_tqs.py <pasta da planta no TQS> <faixas.csv> <planta> --minimo 3.517
"""
from __future__ import annotations

import argparse
import csv
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
G = 9.80665


def main(argv=None) -> int:
    from estructo.tqs.rsx_grelha import ler_grelha_tqs
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("faixas")
    ap.add_argument("planta")
    ap.add_argument("--minimo", type=float, required=True, help="Mk,mín = 0,8·W0·fctk,sup/1,4 (kN·m/m)")
    ap.add_argument("--caso", type=int, default=5, help="índice do caso característico no RSX/WOD")
    ap.add_argument("--b", type=float, default=0.35, help="largura das barras de laje (m)")
    ap.add_argument("--secao", type=int, default=7, help="seção das barras de laje no .GRE")
    ap.add_argument("--pm1", type=float, default=0.80)
    a = ap.parse_args(argv)
    wod = next(Path(a.pasta).glob("FOR*M.WOD"))
    topo = ler_grelha_tqs(str(wod.with_suffix(".RSX")), str(wod.with_suffix(".GRE"))).topologia
    dados, n = wod.read_bytes(), len(topo.barras)
    with open(a.faixas, encoding="utf-8-sig") as arq:
        linhas = [r for r in csv.DictReader(arq, delimiter=";") if r["planta"] == a.planta and r["sinal"] == "+"]
    for r in linhas:
        em_x = r["dir"].upper() == "X"
        xm, ym, comp, larg = (float(r[c]) / 100 for c in ("x_meio", "y_meio", "comprimento", "largura"))
        meio, trans = (xm, ym) if em_x else (ym, xm)
        a0, a1, c0, c1 = meio - comp / 2, meio + comp / 2, trans - larg / 2, trans + larg / 2
        pico = defaultdict(float)
        for bid, br in topo.barras.items():
            p, q = topo.nos[br.no_i], topo.nos[br.no_f]
            if not em_x:
                p, q = p[::-1], q[::-1]
            if (br.secao != a.secao or abs(p[1] - q[1]) > 1e-6 or not c0 <= p[1] <= c1
                    or min(p[0], q[0]) < a0 - 0.01 or max(p[0], q[0]) > a1 + 0.01):
                continue
            w = struct.unpack_from("<4d", dados, 20 + 32 * (a.caso * n + bid - 1))
            s = 1 if q[0] > p[0] else -1
            k = round(p[1], 3)
            pico[k] = max(pico[k], s * w[0], -s * w[1], s * w[2], -s * w[3])
        if not pico:
            continue
        ks = sorted(pico)
        m = [max(pico[k] * G / a.b, a.minimo) for k in ks]
        cortes = [c0] + [(u + v) / 2 for u, v in zip(ks, ks[1:])] + [c1]
        media = sum(v * (t1 - t0) for v, t0, t1 in zip(m, cortes, cortes[1:])) / (c1 - c0)
        regra, mk = max(a.pm1 * max(m), media), float(r["Mk"]) * G
        print(f"{r['lajes']:6s} {r['dir']} {c0:6.2f} a {c1:6.2f}  Mmáx {max(m):.3f}  média {media:.3f}  M̄ {regra:.3f}  "
              f"TQS {mk:.3f}  {100 * (regra / mk - 1):+.2f} %")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
