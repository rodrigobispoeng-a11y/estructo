"""Reações da grelha de uma planta por pilar e por caso: Estructo × .RSX do TQS (VI.11z7, 15/12/2026).

Soma as reações Fz dos nós de apoio dentro de cada pilar (contorno + folga) nas duas grelhas e imprime, caso a caso
(peso próprio, permanente, variável…), o TQS, o Estructo e a diferença. Também a soma das cargas de cada caso. Serve
para saber em que caso (PP, G, Q) está a diferença de reação de uma viga num pilar antes de procurar a causa.

Uso (na pasta do repositório):
    python tools/bench/reacoes_grelha_pilares.py <pasta TQS> "Piso 2" [--pilar P16 --pilar P6] [--criterio K=V]
Casos pareados pela ordem: os NC do .GRE (sem as combinações e sem o NC1 «todas» quando sobra um) × os casos da grelha do Estructo (mesma ordem
impressa no início, conferir os títulos). Dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF = 9.80665
FOLGA = 0.05


def _dentro(contorno, x, y):
    xs = [p[0] for p in contorno]
    ys = [p[1] for p in contorno]
    return min(xs) - FOLGA <= x <= max(xs) + FOLGA and min(ys) - FOLGA <= y <= max(ys) + FOLGA


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("--pilar", action="append", default=[])
    ap.add_argument("--por-no", action="store_true", help="também a reação de cada apoio (nó) do pilar")
    ap.add_argument("--criterio", action="append", default=[], metavar="NOME=VALOR")
    ap.add_argument("--momentos", action="store_true",
                    help="também os momentos dos apoios do pilar (VI.11e3): Σ dos momentos nodais e Σ Fz·braço até o "
                         "centro do contorno, nos dois eixos (tf·m)")
    a = ap.parse_args()

    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])          # noqa: F841
    from estructo.analitico import grelha
    from estructo.tqs import rsx_grelha as rg
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto

    extra = {k: float(v) for k, v in (c.split("=", 1) for c in a.criterio)}
    projeto, edificio = _projeto(a.pasta, extra)
    pav = next(p for p in edificio.pavimentos if p.nome.strip().upper() == a.planta.strip().upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    from estructo.modelo import consistencia_planta as cp
    nomes = {p.id: p.nome for p in edificio.pilares}
    contornos = {}
    for f in (cp._secoes, cp._secoes_do_lance, cp._secoes_que_chegam):
        for pid, sec in f(edificio, pav).items():
            contornos.setdefault(nomes[pid], [tuple(q) for q in sec])

    rsx = sorted(glob.glob(os.path.join(a.pasta, a.planta, "FOR*M.RSX")))[0]
    g = rg.ler_grelha_tqs(rsx)
    nc = [n for n in g.nomes_dos_casos() if n.startswith("NC")]
    casos_e0 = [c.id for c in snap.casos]
    if len(nc) == len(casos_e0) + 1:          # NC1 = todas as cargas juntas: fica de fora do par
        nc = nc[1:]
    casos_e = [c.id for c in snap.casos]
    print("TQS:", nc)
    print("Estructo:", [f"{c.id}:{getattr(c, 'nome', '')}" for c in snap.casos])
    escolhidos = a.pilar or sorted(contornos, key=lambda n: (len(n), n))
    for ic, ce in enumerate(casos_e):
        if ic >= len(nc):
            break
        ct = nc[ic].split()[0]
        res = grelha.resolvido(snap, ce)
        tot_e = sum(r[2] for r in res.reacoes.values()) / TF
        tot_t = sum(g.reacao_do_no(k, ct).fz for k in g.topologia.apoios)
        print(f"\n== caso {ce} × {nc[ic]}: ΣR Estructo {tot_e:9.3f}  TQS {tot_t:9.3f} tf ({tot_e / tot_t - 1:+.2%})")
        for nome in escolhidos:
            c = contornos[nome]
            re_ = sum(r[2] for nid, r in res.reacoes.items() if _dentro(c, snap.no(nid).x, snap.no(nid).y)) / TF
            rt = sum(g.reacao_do_no(k, ct).fz for k in g.topologia.apoios
                     if _dentro(c, *g.topologia.nos[k]))
            d = (re_ / rt - 1) if abs(rt) > 1e-6 else float("nan")
            print(f"  {nome:5s} TQS {rt:8.3f}  Estructo {re_:8.3f}  {d:+7.2%}")
            if a.momentos:
                xc = sum(q[0] for q in c) / len(c)
                yc = sum(q[1] for q in c) / len(c)
                me = [0.0] * 4
                for nid, r in res.reacoes.items():
                    n = snap.no(nid)
                    if _dentro(c, n.x, n.y):
                        me = [me[0] + r[3] / TF, me[1] + r[4] / TF, me[2] + r[2] / TF * (n.y - yc),
                              me[3] - r[2] / TF * (n.x - xc)]
                mt = [0.0] * 4
                for k in g.topologia.apoios:
                    x, y = g.topologia.nos[k][:2]
                    if _dentro(c, x, y):
                        rr = g.reacao_do_no(k, ct)
                        mt = [mt[0] + rr.mx, mt[1] + rr.my, mt[2] + rr.fz * (y - yc), mt[3] - rr.fz * (x - xc)]
                print(f"        Σmx, Σmy, ΣFz·dy, −ΣFz·dx  TQS " + " ".join(f"{v:7.3f}" for v in mt)
                      + "   Estructo " + " ".join(f"{v:7.3f}" for v in me))
            if a.por_no:                            # um apoio por viga (G7) ou por barra de laje (G11)
                for k in g.topologia.apoios:
                    if _dentro(c, *g.topologia.nos[k]):
                        print(f"      TQS  nó {k} {tuple(round(v, 3) for v in g.topologia.nos[k][:2])}: "
                              f"{g.reacao_do_no(k, ct).fz:8.3f}")
                for nid, r in res.reacoes.items():
                    n = snap.no(nid)
                    if _dentro(c, n.x, n.y):
                        print(f"      Est. ({n.x:.3f}, {n.y:.3f}): {r[2] / TF:8.3f}")


if __name__ == "__main__":
    main()
