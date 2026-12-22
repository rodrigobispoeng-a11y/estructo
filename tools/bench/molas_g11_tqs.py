"""Molas G11 de uma planta: .GRE do TQS × grelha do Estructo, nó a nó (VI.11z14, D-2338, 16/12/2026).

No FOR*M.GRE do TQS V26 a barra de laje que chega à face de um pilar vai por RIGID (seção 1) a um nó com mola
(RESTRICOES «E E E»): d/2 = comprimento do RIGID e kz = E·b·d/H/4. Para cada mola imprime a face, d, o b que fecha o
kz com o H dado (`--h`, lance de baixo) e o b da seção da barra de laje que chega à face; com `--estructo`, ao lado,
o kz do G11 do Estructo no nó da face (coeficiente UZ × E do material da grelha do TQS). Serve para achar a regra do
b do pilar fictício (ex.: obra-padrão, Piso 2, faixa da nervurada L9 no P5: b 0,372 no TQS × 0,35).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/molas_g11_tqs.py <pasta TQS> "Piso 2" [--h 3.0] [--estructo]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def molas_tqs(gre: str, h: float) -> list[tuple]:
    """[(face (x, y), nó da mola (x, y), d, kz tf/m, b pelo kz, [b das seções de laje na face])] do .GRE."""
    from tools.bench import gre_tqs_solver as gs
    nos, mats, secs, bars, rest, _casos = gs.ler(gre)
    e = mats[1][0]
    saida = []
    for _bid, (i, j, _m, s) in sorted(bars.items()):
        if s != 1:
            continue
        for a, c in ((i, j), (j, i)):
            if c in rest and a not in rest and rest[c][0] == ["E", "E", "E"]:
                d = 2 * math.dist(nos[a], nos[c])
                kz = rest[c][1][2]
                lajes = [round(secs[s2][4], 4) for (i2, j2, _m2, s2) in bars.values()
                         if s2 != 1 and a in (i2, j2) and secs[s2][10] in (2, 4)]
                if not lajes:            # G7 (viga) e pilar fictício: não é G11
                    continue
                saida.append((nos[a], nos[c], d, kz, kz * 4 * h / (e * d) if d > 0 else 0.0, lajes, e))
    return saida


def molas_estructo(pasta: str, planta: str) -> dict[tuple[float, float], float]:
    """{(x, y) do nó: coeficiente UZ (× E)} dos G11 da grelha carregada do Estructo."""
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto
    projeto, edificio = _projeto(pasta)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    nos = {n.id: n for n in snap.nos}
    saida = {}
    for v in snap.vinculos:
        m = v.mola_regra
        if m is not None and m.regra.startswith("G11:") and m.coeficientes:
            k = {(a, b): x for a, b, x in m.coeficientes}
            n = nos[v.no]
            saida[(round(n.x, 3), round(n.y, 3))] = k.get(("UZ", "UZ"), 0.0)
    return saida


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--h", type=float, default=3.0, help="altura do lance de baixo (m)")
    ap.add_argument("--estructo", action="store_true", help="também o kz do G11 do Estructo no nó da face")
    a = ap.parse_args()
    gre = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.GRE")))[0]
    tqs = molas_tqs(gre, a.h)
    est = molas_estructo(a.pasta, a.planta) if a.estructo else {}
    for face, no, d, kz, b, lajes, e in tqs:
        linha = (f"face ({face[0]:8.4f}; {face[1]:8.4f}) → mola ({no[0]:8.4f}; {no[1]:8.4f})  d {d:.3f}  "
                 f"kz {kz:9.0f} tf/m  b(kz) {b:.3f}  b das seções {lajes}")
        if a.estructo:
            k = est.get((round(face[0], 3), round(face[1], 3)))
            linha += "  Estructo " + (f"{k * e:9.0f} ({(k * e / kz - 1) * 100:+.1f} %)" if k else "—")
        print(linha)


if __name__ == "__main__":
    main()
