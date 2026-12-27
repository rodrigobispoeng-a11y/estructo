"""Carga e flecha do peso próprio da grelha por quadrado de N metros: TQS (FOR*M.GRE + FOR*M.RSX, V26) × Estructo.

Mostra onde as duas grelhas diferem sem casar barra a barra: a flecha de uma laje solta, de uma rampa pendurada ou de um apoio a menos aparece no
quadrado dela (foi o que achou a D-3127 e a D-3128 na OBRA-8). Só imprime; nada do TQS entra no repositório.

Uso: python tools/bench/grelha_carga_flecha_regiao.py PASTA_DO_EDIFICIO PAVIMENTO [--lado 2] [--linhas 14]
"""
from __future__ import annotations

import argparse
import collections
import glob
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from tools.bench.cruzamento_junto_viga_gre import ler  # noqa: E402

TF = 9.80665
INTEIROS = 15      # cabeçalho do .RSX: 15 inteiros; [2] barras; [11:14] bytes dos deslocamentos, dos esforços e das reações de um caso


def do_tqs(prefixo: str):
    """[(x, y, carga em kN)] das barras e [(x, y, uz em mm)] dos nós da planta, no caso 1 (peso próprio)."""
    nos, barras, _tipos = ler(prefixo + ".GRE")
    with open(prefixo + ".RSX", "rb") as fh:
        dados = fh.read()
    cab = struct.unpack(f"<{INTEIROS}i", dados[:4 * INTEIROS])
    inicio = 4 * INTEIROS + sum(cab[11:14])                       # o caso 0 é o conjunto; o 1 é o peso próprio
    ordem = sorted(nos)
    desl = np.frombuffer(dados, "<f8", len(ordem) * 6, inicio).reshape(-1, 6)
    esf = np.frombuffer(dados, "<f8", cab[2] * 12, inicio + cab[11]).reshape(-1, 12) * TF
    cargas = [((nos[a][0] + nos[b][0]) / 2, (nos[a][1] + nos[b][1]) / 2, f[2] + f[8]) for (a, b, *_), f in zip(barras, esf) if abs(nos[a][2]) < 0.5]
    return cargas, [(*nos[n][:2], u[2] * 1e3) for n, u in zip(ordem, desl) if abs(nos[n][2]) < 0.01]


def do_estructo(pasta: str, pavimento: str):
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.analitico import grelha
    from estructo.analitico.solver import snapshot as ss
    from tools.bench.diag_grelha_regiao import _projeto
    projeto, ed = _projeto(pasta)
    pav = next(p for p in ed.pavimentos if p.nome == pavimento)
    g = grelha.carregada(projeto, ed, pav.id, 1, 0)
    r = ss.resolver_snapshot(g, "PP")
    n = {k.id: k for k in g.nos}
    cargas = [((n[b.no_i].x + n[b.no_j].x) / 2, (n[b.no_i].y + n[b.no_j].y) / 2, r.esforcos[b.id][2] + r.esforcos[b.id][8])
              for b in g.barras if b.id in r.esforcos]
    return cargas, [(k.x, k.y, r.deslocamentos[k.id][2] * 1e3) for k in g.nos]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pasta")
    ap.add_argument("pavimento")
    ap.add_argument("--lado", type=float, default=2.0)
    ap.add_argument("--linhas", type=int, default=14)
    a = ap.parse_args()
    gres = sorted(glob.glob(os.path.join(a.pasta, a.pavimento, "FOR*M.GRE")))
    if not gres:
        sys.exit(f"sem FOR*M.GRE em {a.pavimento}")
    q = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])          # carga TQS, carga Estructo, flecha TQS, flecha Estructo
    for i, (cargas, flechas) in enumerate((do_tqs(gres[0][:-4]), do_estructo(a.pasta, a.pavimento))):
        for x, y, v in cargas:
            q[int(x // a.lado), int(y // a.lado)][i] += v
        for x, y, u in flechas:
            c = q[int(x // a.lado), int(y // a.lado)]
            c[2 + i] = min(c[2 + i], u)
    print(f"carga total: TQS {sum(v[0] for v in q.values()):.1f} kN, Estructo {sum(v[1] for v in q.values()):.1f} kN")
    for titulo, k in (("carga (kN)", 0), ("flecha (mm)", 2)):
        print(f"\nmaiores diferenças de {titulo}: x, y, TQS, Estructo")
        for (x, y), v in sorted(q.items(), key=lambda t: -abs(t[1][k] - t[1][k + 1]))[:a.linhas]:
            print(f"{x * a.lado:8.1f} {y * a.lado:8.1f} {v[k]:9.2f} {v[k + 1]:9.2f}")


if __name__ == "__main__":
    main()
