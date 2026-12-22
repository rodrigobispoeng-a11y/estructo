"""Rigidez das barras da grelha de uma planta: FOR*M.GRE do TQS × Estructo, barra a barra (VI.11c2j, 21/12/2026).

Para cada barra do .GRE dentro da caixa pedida, acha a barra do Estructo colinear que contém o meio e compara a inércia
à flexão (I·fator) e a de torção (J·fator / divisor), com as convenções do .GRE lidas por `gre_tqs_solver`
(SECOES: I 0 = b·h³/12; J do retângulo dividido pelo divisor). Lista as que diferem mais que --dif e as que só um lado
tem. Serve para achar a peça de rigidez que muda uma reação quando as cargas já são iguais às do .GRE (geometria,
Piso 1, V1 R P3).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/rigidez_grelha_tqs.py <pasta TQS> "Piso 1" [--caixa 10:14:-0.5:2] [--dif 0.02]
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

from tools.bench.gre_tqs_solver import ler, propriedades  # noqa: E402

TIPO_TQS = {1: "viga", 2: "laje", 4: "nerv"}


def barras_estructo(pasta: str, planta: str, extra: dict | None = None):
    """[(pi, pf, tipo, I·fy, J·fj)] das barras da grelha do Estructo (m⁴)."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto
    projeto, edificio = _projeto(pasta, extra) if extra else _projeto(pasta)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    nos = {n.id: n for n in snap.nos}
    secs = {s.id: s for s in snap.secoes}
    saida = []
    for b in snap.barras:
        s = secs.get(b.secao_id)
        if s is None:
            continue
        _fa, fy, _fz, fj = dict(b.modificadores).get("grelha", (1.0, 1.0, 1.0, 1.0))
        p, q = nos[b.no_i], nos[b.no_j]
        saida.append(((p.x, p.y), (q.x, q.y), b.tipo, s.iy * fy, s.j * fj))
    return saida


def _colinear(segs, pi, pf):
    mx, my = (pi[0] + pf[0]) / 2, (pi[1] + pf[1]) / 2
    L = math.dist(pi, pf)
    dx, dy = (pf[0] - pi[0]) / L, (pf[1] - pi[1]) / L
    for a, d, tipo, i, j in segs:
        La = math.dist(a, d)
        if La < 1e-9:
            continue
        ex, ey = (d[0] - a[0]) / La, (d[1] - a[1]) / La
        px, py = mx - a[0], my - a[1]
        t = px * ex + py * ey
        if abs(ex * dy - ey * dx) < 1e-3 and abs(px * ey - py * ex) < 2e-3 and -1e-6 <= t <= La + 1e-6:
            return tipo, i, j
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--caixa", default=None, metavar="X0:X1:Y0:Y1")
    ap.add_argument("--dif", type=float, default=0.02)
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    a = ap.parse_args()
    gre = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.GRE")))[0]
    nos, _mats, secs, bars, _rest, _casos = ler(gre)
    extra = {k: float(v) for k, v in (c.split("=") for c in a.criterio)} or None
    est = barras_estructo(a.pasta, a.planta, extra)
    cx = [float(v) for v in a.caixa.split(":")] if a.caixa else None
    ruins = n = 0
    for bid, (ni, nf, _m, s) in sorted(bars.items()):
        pi, pf = nos[ni], nos[nf]
        if math.dist(pi, pf) < 1e-9:
            continue
        if cx and not all(cx[0] <= p[0] <= cx[1] and cx[2] <= p[1] <= cx[3] for p in (pi, pf)):
            continue
        st = secs[s]
        tipo_t = TIPO_TQS.get(st[10], str(st[10]))
        if st[10] not in TIPO_TQS:
            continue                                     # elos rígidos do .GRE
        it, jt = propriedades(st)
        n += 1
        achado = _colinear(est, pi, pf)
        txt = f"barra {bid:5d} {tipo_t} sec {s:2d} ({pi[0]:7.3f};{pi[1]:7.3f}) → ({pf[0]:7.3f};{pf[1]:7.3f})"
        if achado is None:
            ruins += 1
            print(f"{txt}  TQS I {it:.3e} J {jt:.3e}  | sem barra no Estructo")
            continue
        tipo_e, ie, je = achado
        ri, rj = ie / it - 1, (je / jt - 1) if jt > 0 else 0.0
        if abs(ri) > a.dif or abs(rj) > a.dif:
            ruins += 1
            print(f"{txt}  TQS I {it:.3e} J {jt:.3e}  | {tipo_e} I {ie:.3e} ({ri:+.1%}) J {je:.3e} ({rj:+.1%})")
    print(f"{ruins} de {n} barras com rigidez fora de ±{a.dif:.0%} (ou sem par)")


if __name__ == "__main__":
    main()
