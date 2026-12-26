"""Cargas de TODAS as barras de laje da grelha de uma planta: FOR*M.GRE do TQS × Estructo em 3 casas (VI.11z30, 19/12/2026).

Para cada caso (PP, Permanente, Variável → CASO 2, 3 e 4 do .GRE) e cada barra de laje do .GRE, a carga do Estructo na
mesma posição (a soma das cargas da barra colinear que contém o meio) arredondada a 3 casas em tf/m, como o TQS grava;
lista as barras que diferem (na 3.ª casa; `--tol`) e a contagem por (caso, tipo, seção do .GRE). Obra-padrão, Piso 2:
264 → 24 com a D-2358 (as que sobram são da treliçada junto do P1 e do P7).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/cargas_gre_planta.py <pasta TQS> "Piso 2" [--lista]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import collections
import glob
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

CASOS = {2: "PP", 3: "Permanente", 4: "Variável"}
TIPO = {1: "viga", 2: "laje", 4: "nerv"}


def segmentos(pasta: str, planta: str) -> dict[str, list]:
    """{caso: [((xi, yi), (xj, yj), q tf/m, tipo da barra)]} da grelha carregada do Estructo, uma linha por barra."""
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto
    from tools.bench.gre_tqs_solver import TF
    projeto, edificio = _projeto(pasta)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    nos = {n.id: n for n in snap.nos}
    barras = {b.id: b for b in snap.barras}
    soma: dict = collections.defaultdict(float)
    for c in snap.cargas:
        b = barras[c.barra_id]
        soma[(c.caso, b.id)] += c.q[2] / TF
    saida: dict[str, list] = collections.defaultdict(list)
    for (caso, bid), q in soma.items():
        b = barras[bid]
        saida[caso].append(((nos[b.no_i].x, nos[b.no_i].y), (nos[b.no_j].x, nos[b.no_j].y), q, b.tipo))
    return saida


def _no_estructo(segs, pi, pf, laje: bool) -> float:
    mx, my = (pi[0] + pf[0]) / 2, (pi[1] + pf[1]) / 2
    L = math.dist(pi, pf)
    dx, dy = (pf[0] - pi[0]) / L, (pf[1] - pi[1]) / L
    for a, d, q, tipo in segs:
        La = math.dist(a, d)
        if (tipo == "grelha_laje") != laje or La < 1e-9:
            continue
        ex, ey = (d[0] - a[0]) / La, (d[1] - a[1]) / La
        px, py = mx - a[0], my - a[1]
        t = px * ex + py * ey
        # as coordenadas do .GRE têm 3 casas: numa barra de 8 cm isso já gira a direção mais que 0,001 (D-2498)
        if abs(ex * dy - ey * dx) < max(1e-3, 0.0011 / L) and abs(px * ey - py * ex) < 2e-3 and -1e-6 <= t <= La + 1e-6:
            return q
    return 0.0


def main() -> None:
    from tools.bench import gre_tqs_solver as gs
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--lista", action="store_true", help="listar as barras que diferem")
    ap.add_argument("--tol", type=float, default=0.0004,
                    help="diferença aceita em tf/m (padrão: qualquer diferença na 3.ª casa; D-2455: com 0,0011 uma "
                         "carga 0,5 %% menor não aparecia)")
    a = ap.parse_args()
    g = gs.Grelha(min(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.GRE"))))
    est = segmentos(a.pasta, a.planta)
    contagem: collections.Counter = collections.Counter()
    for nc, caso in CASOS.items():
        for bid, (ni, nf, _m, s) in sorted(g.bars.items()):
            tipo = g.secs[s][10]
            if tipo == 1 or nc - 1 >= len(g.casos):
                continue
            pi, pf = g.nos[ni], g.nos[nf]
            qt, qe = g.casos[nc - 1].get(bid, 0.0), _no_estructo(est.get(caso, []), pi, pf, True)
            if abs(round(qe, 3) - qt) > a.tol:
                contagem[(caso, TIPO.get(tipo, "?"), s)] += 1
                if a.lista:
                    print(f"{caso:10s} barra {bid:5d} {TIPO.get(tipo, '?')} sec {s:2d} ({pi[0]:.3f}; {pi[1]:.3f}) → "
                          f"({pf[0]:.3f}; {pf[1]:.3f})  TQS {qt:8.4f}  Estructo {qe:8.4f}")
    for k, n in sorted(contagem.items()):
        print(f"{k[0]:10s} {k[1]:5s} sec {k[2]:2d}: {n}")
    print(f"barras de laje com carga ≠ .GRE (3 casas): {sum(contagem.values())}")


if __name__ == "__main__":
    main()
