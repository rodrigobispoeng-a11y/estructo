"""Vínculos e barras da grelha do Estructo numa região da planta (VI.11c, 20/12/2026, D-2367).

Monta o projeto como o `tools/validar_obra.py` (o `_projeto` do `diag_grelha_regiao.py`) e lista, dentro do retângulo
[x0, x1] × [y0, y1] (m), cada vínculo (nó, motivo, regra da mola) e cada barra com as duas pontas dentro, com o motivo
da origem. Serve para ver o caminho da laje ao pilar (G11 na face, elo rígido ao centroide ou ao apoio da viga) e
comparar com o .GRE do TQS (`diag_grelha_regiao.py --so-tqs`).

Uso (na pasta do repositório):
    python tools/bench/vinculos_grelha_regiao.py <pasta TQS> "Piso 1" 11.6 12.4 -0.4 0.4 [--criterio NOME=VALOR]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("caixa", nargs=4, type=float, metavar=("X0", "X1", "Y0", "Y1"))
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    a = ap.parse_args()
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto
    extra = {k: float(v) for k, v in (c.split("=", 1) for c in a.criterio)}
    projeto, edificio = _projeto(a.pasta, extra)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == a.planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    x0, x1, y0, y1 = a.caixa
    dentro = {n.id: n for n in snap.nos if x0 <= n.x <= x1 and y0 <= n.y <= y1}
    for v in snap.vinculos:
        if v.no in dentro:
            n = dentro[v.no]
            regra = v.mola_regra.regra[:70] if v.mola_regra else ""
            print(f"vínculo ({n.x:7.3f}; {n.y:7.3f}) {v.origem[0].motivo:22s} {regra}")
    for b in snap.barras:
        if b.no_i in dentro and b.no_j in dentro:
            ni, nj = dentro[b.no_i], dentro[b.no_j]
            motivos = ", ".join(o.motivo for o in b.origem[:2])
            print(f"barra {b.tipo:12s} ({ni.x:7.3f}; {ni.y:7.3f}) → ({nj.x:7.3f}; {nj.y:7.3f})  {motivos}")


if __name__ == "__main__":
    main()
