"""Cargas da grelha por linha de barras, TQS × Estructo (VI.11e3f, D-2553/D-2554): em cada retângulo pedido, o
comprimento e as cargas de peso próprio, permanente e variável (tf) de cada linha de barras de laje, e o total.
O TQS vem do FOR####M.GRE (casos 2, 3 e 4); o Estructo, da grelha carregada com os critérios lidos do TQS. Só leitura.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/cargas_linha_grelha_tqs.py <pasta TQS> <planta> x0,x1,y0,y1 [...]
     [--secoes-de-viga 1,2,3]
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

TF = 9.80665
CASOS_TQS = (2, 3, 4)                    # peso próprio, permanente, acidental


def cargas_do_gre(texto: str) -> dict[int, dict[int, float]]:
    """{caso: {barra: tf/m}} das linhas «barra … FUZLL valor» do .GRE."""
    caso, q = 0, defaultdict(lambda: defaultdict(float))
    for linha in texto.splitlines():
        a = linha.split()
        if linha.startswith("CASO"):
            caso = int(a[1])
        elif "FUZLL" in a:
            j = a.index("FUZLL")
            if len(a) > j + 1:
                q[caso][int(a[0])] += float(a[j + 1])
    return q


def _linha(pa, pb, caixa):
    """((direção, coordenada), comprimento) da barra dentro da caixa; None fora dela."""
    x0, x1, y0, y1 = caixa
    if not (x0 <= min(pa[0], pb[0]) and max(pa[0], pb[0]) <= x1 and y0 <= min(pa[1], pb[1])
            and max(pa[1], pb[1]) <= y1):
        return None
    d = abs(pa[0] - pb[0]) + abs(pa[1] - pb[1])
    return (("x", round(pa[1], 3)) if abs(pa[1] - pb[1]) < 1e-6 else ("y", round(pa[0], 3))), d


def _imprimir(titulo, linhas):
    print(titulo, "linha: comprimento (m), peso próprio, permanente, variável (tf)")
    for k in sorted(linhas):
        print(f"  {k[0]} {k[1]:8.3f}  " + " ".join(f"{v:7.3f}" for v in linhas[k]))
    print("  total      " + " ".join(f"{sum(v[i] for v in linhas.values()):7.3f}" for i in range(4)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("planta")
    ap.add_argument("caixas", nargs="+")
    ap.add_argument("--secoes-de-viga", default="1,2,3")
    a = ap.parse_args(argv)
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    from estructo.tqs import rsx_grelha as rg
    from estructo.vigas import processamento as vp
    from tools.bench.diag_grelha_regiao import _projeto

    gre = next((Path(a.pasta) / a.planta).glob("FOR*M.GRE")).read_bytes()
    g, q = rg.ler_gre(gre), cargas_do_gre(gre.decode("latin1"))
    vigas = {int(v) for v in a.secoes_de_viga.split(",")}
    projeto, edificio = _projeto(a.pasta)
    pav = next(p for p in edificio.pavimentos if p.nome.upper() == a.planta.upper())
    snap = vp.grelha_carregada(projeto, edificio, pav.id)
    casos = [c.id for c in snap.casos]
    for texto in a.caixas:
        caixa = tuple(float(v) for v in texto.split(","))
        print("#####", texto)
        linhas = defaultdict(lambda: [0.0] * 4)
        for b in g.barras.values():
            r = None if b.secao in vigas else _linha(g.nos[b.no_i], g.nos[b.no_f], caixa)
            if r:
                linhas[r[0]][0] += r[1]
                for i, c in enumerate(CASOS_TQS, start=1):
                    linhas[r[0]][i] += q[c][b.id] * r[1]
        _imprimir("TQS", linhas)
        linhas, onde = defaultdict(lambda: [0.0] * 4), {}
        for b in snap.barras:
            ni, nj = snap.no(b.no_i), snap.no(b.no_j)
            r = _linha((ni.x, ni.y), (nj.x, nj.y), caixa) if b.tipo == "grelha_laje" else None
            if r:
                onde[b.id] = r
                linhas[r[0]][0] += r[1]
        for c in snap.cargas:
            if c.barra_id in onde and casos.index(c.caso) < 3:
                k, d = onde[c.barra_id]
                trecho = getattr(c, "trecho", None)
                linhas[k][1 + casos.index(c.caso)] -= c.q[2] / TF * ((trecho[1] - trecho[0]) if trecho else d)
        _imprimir("Estructo", linhas)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
