"""Cargas das barras de laje de um FOR*M.GRE do TQS por linha da malha (VI.11z33, D-2361, 19/12/2026).

O .GRE grava as cargas em tf/m com 3 casas: numa laje com 0,1 tf/m² a vigota de 0,42 m fica com 0,044 e a regra de
repartição some no arredondamento. A sonda da D-2361 roda a obra no TQS com cargas grandes só nas lajes estudadas
(G = 10 e Q = 100 tf/m²: 5 algarismos) e lê aqui, por linha da malha (horizontal y = c ou vertical x = c), o trecho, as
seções e as cargas dos casos 2 a 4; com `--p` imprime q/(p·b) (a «largura de carga» relativa à seção).

Uso:
    # 1) pacote de ida com as cargas grandes (na máquina do TQS; cm e tf, como o ida.json da ponte)
    python tools/bench/cargas_trelicada_gre.py --variar ida.json ida-sonda.json "Piso 2" L1 L2 --g 10 --q 100
    # 2) montar no TQS (tools/tqs_ponte/montar_no_tqs.py ida-sonda.json --tudo --limpos --nome EST-…)
    # 3) ler a grelha (caixa em m para só a região das lajes)
    python tools/bench/cargas_trelicada_gre.py "C:/TQS/EST-…/Piso 2/FOR0004M.GRE" --caixa 0 0 5.3 10.1 --p 100
Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def variar(entrada: str, saida: str, planta: str, lajes: list[str], g: float, q: float) -> int:
    """Grava `saida` com as cargas por área (G, Q em tf/m²) trocadas nas lajes da planta; devolve quantas trocou."""
    with open(entrada, encoding="utf-8") as f:
        ida = json.load(f)
    n = 0
    for p in ida["plantas"]:
        if p["nome"] != planta:
            continue
        for laje in p.get("lajes", []):
            if laje.get("nome") in lajes:
                laje["cargas"] = {"G": g, "Q": q}
                n += 1
    with open(saida, "w", encoding="utf-8") as f:
        json.dump(ida, f, ensure_ascii=False)
    return n


def linhas(gre: str, caixa=None) -> dict:
    """{(«H»|«V», coordenada): [(início, fim, seção, (q2, q3, q4))]} das barras de laje (tipo de seção ≠ 1)."""
    from tools.bench.gre_tqs_solver import ler
    nos, _mats, secs, bars, _rest, casos = ler(gre)
    out = collections.defaultdict(list)
    for b, (ni, nf, _mat, sec) in bars.items():
        (x1, y1), (x2, y2) = nos[ni], nos[nf]
        if caixa and not all(caixa[0] <= x <= caixa[2] and caixa[1] <= y <= caixa[3] for x, y in ((x1, y1), (x2, y2))):
            continue
        if sec in (1, 2) or secs[sec][-1] == 1:
            continue                                  # rígidas e vigas
        horiz = abs(y1 - y2) < 1e-6
        chave = ("H", round(y1, 4)) if horiz else ("V", round(x1, 4))
        a, c = (min(x1, x2), max(x1, x2)) if horiz else (min(y1, y2), max(y1, y2))
        out[chave].append((round(a, 4), round(c, 4), sec, tuple(casos[k].get(b, 0.0) for k in (1, 2, 3))))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gre", nargs="?")
    ap.add_argument("--caixa", nargs=4, type=float, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--p", type=float, help="carga por área do caso 4 (tf/m²) para imprimir q/(p·b)")
    ap.add_argument("--variar", nargs="+", metavar="ARG", help="ida.json saida.json PLANTA LAJE...")
    ap.add_argument("--g", type=float, default=10.0)
    ap.add_argument("--q", type=float, default=100.0)
    a = ap.parse_args()
    if a.variar:
        ent, sai, planta, *lajes = a.variar
        print(f"lajes alteradas: {variar(ent, sai, planta, lajes, a.g, a.q)}")
        return
    from tools.bench.gre_tqs_solver import ler
    secs = ler(a.gre)[2]
    for chave, barras in sorted(linhas(a.gre, a.caixa).items()):
        barras.sort()
        grupos = collections.OrderedDict()
        for ini, fim, sec, q in barras:
            grupos.setdefault(q, []).append((ini, fim, sec))
        for q, trechos in grupos.items():
            sec = secs[trechos[0][2]]
            b = sec[6] if sec[6] > 0 else sec[4]          # seção T: a mesa (o intereixo); retângulo: b
            rel = f"  q/(p·b) {-q[2] / (a.p * b):.5f}" if a.p and b > 0 else ""
            comp = sum(f - i for i, f, _s in trechos)
            print(f"{chave[0]} {chave[1]:8.4f}  {trechos[0][0]:.4f}–{trechos[-1][1]:.4f} (L {comp:.3f})  "
                  f"seções {sorted({s for *_x, s in trechos})}  b {b:.4f}  q {q}{rel}")


if __name__ == "__main__":
    main()
