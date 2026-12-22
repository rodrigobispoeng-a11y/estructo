"""Nós da grelha de uma planta que só um dos lados tem: Estructo × .RSX do TQS (VI.11c2, 20/12/2026).

Lista os nós do Estructo sem nó do TQS a até `--tol` (padrão 3 mm) e os do TQS sem par no Estructo, dentro de uma
caixa opcional. Serve para achar cruzamentos de linhas que um cria e o outro não (D-2339, D-2367).

    python tools/bench/nos_grelha_diferenca.py <pasta TQS> "Piso 1" [--caixa X0 X1 Y0 Y1] [--criterio NOME=VALOR]
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tools.bench.diag_grelha_regiao import _projeto  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--caixa", nargs=4, type=float, default=None)
    ap.add_argument("--tol", type=float, default=0.003)
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    a = ap.parse_args()
    extra = {k: float(v) for k, v in (c.split("=", 1) for c in a.criterio)}

    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.tqs import rsx_grelha as rg
    from estructo.vigas import processamento as vp
    projeto, edificio = _projeto(a.pasta, extra)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == a.planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    rsx = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.RSX")))
    t = rg.ler_grelha_tqs(rsx[0]).topologia

    def na_caixa(x, y):
        if a.caixa is None:
            return True
        x0, x1, y0, y1 = a.caixa
        return x0 <= x <= x1 and y0 <= y <= y1

    est = [(n.x, n.y) for n in snap.nos if na_caixa(n.x, n.y)]
    tq = [(x, y) for x, y in t.nos.values() if na_caixa(x, y)]

    def sem_par(lista, outra):
        return sorted(p for p in lista if not any(math.dist(p, q) <= a.tol for q in outra))

    so_e, so_t = sem_par(est, tq), sem_par(tq, est)
    print(f"Estructo {len(est)} nós, TQS {len(tq)} nós; só no Estructo {len(so_e)}, só no TQS {len(so_t)}")
    for nome, lista in (("só no Estructo", so_e), ("só no TQS", so_t)):
        print(nome)
        for x, y in lista:
            print(f"  ({x:8.3f}; {y:8.3f})")


if __name__ == "__main__":
    main()
