"""Lista as barras de laje da grelha do Estructo com b da seção diferente do espaçamento da malha e conta as seções das
barras de laje do FOR*M.GRE do TQS (VI.11z13, D-2337: no TQS V26 toda barra de laje maciça tem b = espaçamento).

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/secoes_laje_grelha.py <pasta da obra TQS> <planta> [--b 0.35]
"""
import argparse
import glob
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tools.bench.gre_tqs_solver import ler  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--b", type=float, default=0.35)
    a = ap.parse_args()
    gre = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.GRE")))
    if gre:
        _nos, _mats, secs, bars = ler(gre[0])[:4]
        tqs = Counter((secs[s][3], secs[s][4]) for _ni, _nf, _m, s in bars.values() if secs[s][10] in (2, 4))
        print("TQS (h, b) das barras de laje:", dict(tqs))
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from tools.bench.diag_grelha_regiao import _projeto
    from estructo.vigas import processamento as vp
    projeto, ed = _projeto(a.pasta)
    pav = next(p for p in ed.pavimentos if p.nome.strip().upper() == a.planta.upper())
    snap = vp.grelha_carregada(projeto, ed, pav.id)
    nn = {n.id: n for n in snap.nos}
    sec = {s.id: dict(s.dimensoes) for s in snap.secoes}
    larguras = Counter()
    for b in snap.barras:
        if b.tipo != "grelha_laje" or "b" not in sec[b.secao_id] or "bw" in sec[b.secao_id]:
            continue
        bb = round(sec[b.secao_id]["b"], 4)
        larguras[bb] += 1
        if abs(bb - a.b) > 1e-3:
            p, q = nn[b.no_i], nn[b.no_j]
            print(f"b {bb:.4f}  ({p.x:.3f}; {p.y:.3f}) – ({q.x:.3f}; {q.y:.3f})")
    print("Estructo b das barras retangulares de laje:", sorted(larguras.items()))


if __name__ == "__main__":
    main()
