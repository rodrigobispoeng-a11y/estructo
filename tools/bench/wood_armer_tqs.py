"""Confere a regra de Wood–Armer da D-2466 no FOR####M.WOD do TQS (só leitura): em cada ponta de barra de laje maciça,
|Mxy| gravado = |média dos Mx das barras de laje perpendiculares do nó|, ou o da outra ponta sem elas; 0 na ponta
plastificada. As seções de laje são as retangulares da espessura da laje ou do capitel no .GRE; as plastificadas têm a
mesma largura e a inércia dividida por 40.

Uso: python tools/bench/wood_armer_tqs.py <pasta da planta no TQS> --laje 5,7 --plastificada 6,8 [--caso 5]
"""
from __future__ import annotations

import argparse
import struct
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(argv=None) -> int:
    from estructo.lajes.wood_armer import media_no_no
    from estructo.tqs.rsx_grelha import ler_grelha_tqs
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--laje", required=True, help="seções das barras de laje no .GRE, com vírgula")
    ap.add_argument("--plastificada", default="", help="seções das pontas plastificadas")
    ap.add_argument("--caso", type=int, default=5, help="índice do caso no RSX/WOD (5: soma característica)")
    a = ap.parse_args(argv)
    laje, plast = ({int(v) for v in t.split(",") if v} for t in (a.laje, a.plastificada))
    wod = next(Path(a.pasta).glob("FOR*M.WOD"))
    g = ler_grelha_tqs(str(wod.with_suffix(".RSX")), str(wod.with_suffix(".GRE")))
    topo, barras, dados = g.topologia, g.resultados.casos[a.caso].barras, wod.read_bytes()
    n, eixo, no = len(topo.barras), {}, defaultdict(list)
    for i, b in topo.barras.items():
        p, q = topo.nos[b.no_i], topo.nos[b.no_f]
        eixo[i] = "x" if abs(p[1] - q[1]) < 1e-6 else "y" if abs(p[0] - q[0]) < 1e-6 else ""
        if b.secao in laje:
            no[b.no_i].append(i)
            no[b.no_f].append(i)
    erros = defaultdict(list)
    for i, b in topo.barras.items():
        if b.secao not in laje | plast:
            continue
        w = struct.unpack_from("<4d", dados, 20 + 32 * (a.caso * n + i - 1))
        perp = [[barras[j - 1].mx_i for j in no[k] if eixo[j] and eixo[j] != eixo[i]] for k in (b.no_i, b.no_f)]
        for k in (0, 1):
            regra = 0.0 if b.secao in plast else abs(media_no_no(perp[k], perp[1 - k]))
            tipo = "plastificada" if b.secao in plast else "com perpendicular" if perp[k] else "pela outra ponta"
            erros[tipo].append((abs(abs(w[k] - w[k + 2]) / 2 - regra), regra, i))
    for tipo, v in sorted(erros.items()):
        pior = max(v)
        print(f"{tipo:18} {len(v):5} pontas  maior erro {pior[0]:.2e} tf·m (barra {pior[2]})  "
              f"maior |Mxy| {max(r for _e, r, _i in v):.4f} tf·m")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
