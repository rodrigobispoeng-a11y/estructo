"""Linhas da malha dentro de cada faixa negativa de continuidade (FAN) do TQS, para achar a regra do agrupamento (D-2468;
só leitura). Por apoio: Mk gravado × máximo e média das linhas (com piso no Md,mín), e entre que valores do fator sobre a
média das linhas internas tem de cair o limite que separa a zona do pico.

Uso: python tools/bench/faixas_negativas_tqs.py <pasta da planta no TQS> <faixas.csv> --planta Cobertura --laje 7,8
     --malha 0.35 --piso 0.3594 [--caso 5]        (momentos em tf·m/m; faixas.csv: leitor das FAP/FAN)
"""
from __future__ import annotations

import argparse
import csv
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(argv=None) -> int:
    from estructo.tqs.rsx_grelha import ler_grelha_tqs
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("faixas")
    ap.add_argument("--planta", required=True)
    ap.add_argument("--laje", required=True, help="seções das barras de laje no .GRE, com vírgula")
    ap.add_argument("--malha", type=float, required=True, help="b da seção da barra, m")
    ap.add_argument("--piso", type=float, required=True, help="Md,mín característico, tf·m/m")
    ap.add_argument("--caso", type=int, default=5, help="índice do caso no WOD (5: soma característica)")
    a = ap.parse_args(argv)
    laje = {int(v) for v in a.laje.split(",")}
    wod = next(Path(a.pasta).glob("FOR*M.WOD"))
    topo = ler_grelha_tqs(str(wod.with_suffix(".RSX")), str(wod.with_suffix(".GRE"))).topologia
    dados, n = wod.read_bytes(), len(topo.barras)
    apoios = defaultdict(list)
    with open(a.faixas, encoding="utf-8-sig") as arq:
        for r in csv.DictReader(arq, delimiter=";"):
            if r["planta"] != a.planta or r["sinal"] != "-" or len(r["lajes"].split()) != 2:
                continue
            em_x = r["dir"].upper() == "X"
            xm, ym, comp, larg = (float(r[k]) / 100 for k in ("x_meio", "y_meio", "comprimento", "largura"))
            u, v = (xm, ym) if em_x else (ym, xm)
            linhas: dict = {}
            for i, b in topo.barras.items():
                if b.secao not in laje:
                    continue
                p, q = topo.nos[b.no_i], topo.nos[b.no_f]
                if not em_x:
                    p, q = p[::-1], q[::-1]
                if (abs(p[1] - q[1]) > 1e-6 or not v - larg / 2 <= p[1] <= v + larg / 2
                        or min(p[0], q[0]) < u - comp / 2 - a.malha or max(p[0], q[0]) > u + comp / 2 + a.malha):
                    continue
                _, _, mi, mf = struct.unpack_from("<4d", dados, 20 + 32 * (a.caso * n + i - 1))
                s = 1 if q[0] > p[0] else -1
                k = round(p[1], 3)
                linhas[k] = max(linhas.get(k, 0.0), -s * mi / a.malha, s * mf / a.malha)
            if linhas:
                apoios[r["lajes"], r["dir"]].append((v - larg / 2, v + larg / 2, comp, -float(r["Mk"]),
                                                     [linhas[k] for k in sorted(linhas)]))
    for (lajes, d), zonas in apoios.items():
        zonas.sort()
        print(f"{lajes} {d}")
        for t0, t1, comp, mk, ms in zonas:
            media = sum(max(m, a.piso) for m in ms) / len(ms)
            print(f"  {t0:6.2f}..{t1:5.2f} L {comp:.2f}  Mk {mk:.4f}  máx {max(ms):.4f}  média com piso {media:.4f}  "
                  + " ".join(f"{m:.3f}" for m in ms))
        meio = zonas[1:-1]
        if len(meio) < 1:
            continue
        todas = [m for z in meio for m in z[4]]
        media = sum(max(m, a.piso) for m in todas) / len(todas)
        pico = max(meio, key=lambda z: max(z[4]))
        fora = [m for z in meio if z is not pico for m in z[4]]
        faixa = f"{max(fora) / media:.3f} a {min(pico[4]) / media:.3f}" if fora else f"acima de {max(todas) / media:.3f}"
        print(f"  limite / média das linhas internas: {faixa}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
