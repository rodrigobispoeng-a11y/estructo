"""Compara a seção das barras de viga da grelha do Estructo com a do FOR*M.GRE do TQS (mesa bf/hf e inércia).

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/mesas_grelha_tqs.py <pasta da obra TQS> <planta> [--dif 0.02]
Lista, por viga e trecho, as barras em que a inércia do Estructo difere da do TQS mais que --dif (fração).
VI.11z5 (D-2326): achado da V8 do Piso 2 da obra-padrão (mesa assimétrica × T simétrico pelo menor lado).
"""
import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tools.bench.gre_tqs_solver import ler  # noqa: E402


def _inercia_tqs(sec):
    i, h, b, bf, hf = sec[0], sec[3], sec[4], sec[6], sec[7]
    if i > 0:
        return i
    return b * h ** 3 / 12


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--dif", type=float, default=0.02)
    a = ap.parse_args()
    gre = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.GRE")))[0]
    nos, mats, secs, bars, rest, casos = ler(gre)[:6]
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from tools.bench.diag_grelha_regiao import _projeto
    from estructo.vigas import processamento as vp
    projeto, ed = _projeto(a.pasta)
    pav = next(p for p in ed.pavimentos if p.nome.strip().upper() == a.planta.upper())
    snap = vp.grelha_carregada(projeto, ed, pav.id)
    nn = {n.id: n for n in snap.nos}
    sec_e = {s.id: s for s in snap.secoes}
    vigas = []
    for b in snap.barras:
        if b.tipo != "grelha_viga" or b.secao_id not in sec_e:
            continue
        p, q = nn[b.no_i], nn[b.no_j]
        vigas.append(((p.x, p.y), (q.x, q.y), sec_e[b.secao_id], b.origem[0].elemento_id))
    nome = {v.id: v.nome for v in pav.vigas}

    def achar(x, y):
        for (x0, y0), (x1, y1), s, vid in vigas:
            if min(x0, x1) - 1e-3 <= x <= max(x0, x1) + 1e-3 and min(y0, y1) - 1e-3 <= y <= max(y0, y1) + 1e-3:
                if abs((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) < 1e-3 * max(1.0, abs(x1 - x0) + abs(y1 - y0)):
                    return s, vid
        return None, None
    vistos = set()
    n = ruins = 0
    for bid, (ni, nf, m, s) in sorted(bars.items()):
        st = secs[s]
        if st[10] != 1:
            continue
        (x0, y0), (x1, y1) = nos[ni], nos[nf]
        se, vid = achar((x0 + x1) / 2, (y0 + y1) / 2)
        if se is None or (vid, s) in vistos:
            continue
        vistos.add((vid, s))
        n += 1
        it = _inercia_tqs(st)
        d = dict(se.dimensoes)
        bf_e = d.get("bw", 0) + d.get("b_esq", 0) + d.get("b_dir", 0)
        rel = se.iy / it - 1
        if abs(rel) > a.dif:
            ruins += 1
            print(f"{nome.get(vid, vid):6s} ({x0:.2f},{y0:.2f}) TQS bf {st[6]:.4f} hf {st[7]:.3f} I {it:.6f} | Estructo "
                  f"b_esq {d.get('b_esq', 0):.4f} b_dir {d.get('b_dir', 0):.4f} hf {d.get('hf_esq', 0):.3f}/"
                  f"{d.get('hf_dir', 0):.3f} I {se.iy:.6f} ({rel:+.1%})")
    print(f"{ruins} de {n} trechos fora de ±{a.dif:.0%}")


if __name__ == "__main__":
    main()
