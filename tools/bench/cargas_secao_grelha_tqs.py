"""Cargas por metro das barras de laje da grelha, por seção e direção, TQS × Estructo (VI.11e3n, D-2616): em cada retângulo pedido, os
valores distintos de peso próprio, permanente e variável (tf/m) e o comprimento de barra com cada um. O TQS vem do
FOR####M.GRE (3 casas); o Estructo, da grelha carregada com os critérios lidos do TQS. Só leitura.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/cargas_secao_grelha_tqs.py <pasta TQS> <planta> x0,x1,y0,y1 [...]
     [--secoes-de-viga 1,2,3]
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

TF = 9.80665


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("caixas", nargs="+")
    ap.add_argument("--secoes-de-viga", default="1,2,3")
    a = ap.parse_args(argv)
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.analitico import cargas as cg
    from estructo.vigas import processamento as vp
    from tools.bench.cargas_linha_grelha_tqs import cargas_do_gre
    from tools.bench.diag_grelha_regiao import _projeto
    from tools.bench.gre_tqs_solver import ler

    arq = str(next((Path(a.pasta) / a.planta).glob("FOR*M.GRE")))
    nos, _m, secs, bars, _r, _c = ler(arq)
    q = cargas_do_gre(Path(arq).read_text(encoding="latin-1"))
    vigas = {int(v) for v in a.secoes_de_viga.split(",")}
    projeto, edificio = _projeto(a.pasta, {})
    pav = next(p for p in edificio.pavimentos if p.nome.upper() == a.planta.upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    geo, secoes = cg._Geometria(snap), {s.id: s for s in snap.secoes}
    nossas = defaultdict(lambda: defaultdict(float))
    for c in snap.cargas:
        if hasattr(c, "barra_id") and hasattr(c, "q"):
            nossas[c.barra_id][c.caso] -= c.q[2] / TF

    def dentro(p, r, cx):
        return cx[0] <= (p[0] + r[0]) / 2 <= cx[1] and cx[2] <= (p[1] + r[1]) / 2 <= cx[3]

    def direcao(p, r):
        return "x" if abs(p[1] - r[1]) < abs(p[0] - r[0]) else "y"
    for texto in a.caixas:
        cx = tuple(float(v) for v in texto.split(","))
        for nome in ("TQS", "Estructo"):
            grupos = defaultdict(float)
            if nome == "TQS":
                for i, (p, r, _mt, s) in bars.items():
                    if s not in vigas and dentro(nos[p], nos[r], cx):
                        comp = max(abs(nos[p][k] - nos[r][k]) for k in (0, 1))
                        b = secs[s][4], "T" if secs[s][6] > 0 else ""
                        grupos[(f"{b[0] * 100:5.1f}{b[1]}", direcao(nos[p], nos[r]),
                                *(round(-q[c].get(i, 0.0), 4) for c in (2, 3, 4)))] += comp
            else:
                for b in snap.barras:
                    p, r, comp = geo.trecho(b.id)
                    if b.tipo == "grelha_laje" and comp > 1e-6 and dentro(p, r, cx):
                        d = dict(secoes[b.secao_id].dimensoes)
                        nervura = secoes[b.secao_id].forma == "T_nervura"
                        w = (d["bw_inferior"] + d["bw_superior"]) / 2 if nervura else d.get("b", 0.0)
                        grupos[(f"{w * 100:5.1f}{'T' if nervura else ''}", direcao(p, r),
                                *(round(nossas[b.id].get(c, 0.0), 4) for c in ("PP", "Permanente", "Variável")))] += comp
            print(f"##### {texto} {nome}: b (cm), direção, PP, permanente, variável (tf/m), comprimento (m)")
            for k, comp in sorted(grupos.items()):
                print("  ", *k, round(comp, 3))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
