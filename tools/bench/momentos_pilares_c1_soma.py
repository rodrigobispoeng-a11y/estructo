"""Momentos de pilar: o caso 1 do TQS × a soma dos casos 2 a 4 do próprio TQS × o Estructo (VI.11z21, D-2353).

O caso 1 do FOR*.RSX («Todas permanentes e acidentais», o da CARPIL) não é a soma dos casos 2 a 4 (PP, Permanente,
Acidental): a grelha de cada caso tem as cargas gravadas com 3 casas em tf/m. Para cada lance de pilar, o |M| máximo
das pontas nos dois eixos (o menor e o maior) no Estructo (soma PP + Permanente + Variável), no caso 1 e na soma dos
casos 2 a 4 do TQS; conta os lances fora da meta de 5 % (piso: 5 % do maior |M| da obra) e quantos ficam dentro com a
folga |caso 1 − soma| do próprio TQS. Com `--vtn`, os casos 9 × 10 a 12 e o pórtico VTN do Estructo.

Usa o pickle do `momentos_pilares_rsx.py` (`--guardar`). Pilar com produto de inércia (L, U) sai da conta: os momentos
do Estructo aqui estão nos eixos globais (o comparador do placar os gira aos principais, D-2301).

Uso (na pasta do repositório; QT_QPA_PLATFORM=offscreen):
    python tools/bench/momentos_pilares_rsx.py <pasta TQS> --guardar /tmp/portico.pkl P9
    python tools/bench/momentos_pilares_c1_soma.py <pasta TQS> /tmp/portico.pkl [--vtn] [--sem P1]
Os dados das obras ficam fora do repositório.
"""
from __future__ import annotations

import argparse
import math
import os
import pickle
import sys

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TF = 9.80665
META = 0.05


def _pontas_tqs(por, casos_rsx, numeros):
    """[(x, y, z0, z1, ponta de baixo, ponta de cima)] das barras verticais, somando os casos pedidos (com sinal)."""
    saida = []
    for b, (ni, nj) in por.barras.items():
        a, c = por.nos[ni], por.nos[nj]
        if math.hypot(c[0] - a[0], c[1] - a[1]) > 1e-3 or abs(c[2] - a[2]) < 1e-3:
            continue
        e = np.zeros(12)
        for k in numeros:
            e += np.array(casos_rsx[k - 1][b - 1])
        i, j = e[:6], e[6:]
        lo, hi = (i, j) if a[2] < c[2] else (j, i)
        saida.append((a[0], a[1], min(a[2], c[2]), max(a[2], c[2]), lo, hi))
    return saida


def _m_lance(pontas, x, y, z0, z1):
    tr = [t for t in pontas if abs(t[0] - x) < 0.15 and abs(t[1] - y) < 0.15 and t[2] > z0 - 0.05
          and t[3] < z1 + 0.05]
    if not tr:
        return None
    my = max(max(abs(t[4][4]), abs(t[5][4])) for t in tr) * TF
    mz = max(max(abs(t[4][5]), abs(t[5][5])) for t in tr) * TF
    return sorted((my, mz))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("pickle")
    ap.add_argument("--vtn", action="store_true")
    ap.add_argument("--sem", action="append", default=[], help="pilar fora da conta (L, U: eixos principais)")
    a = ap.parse_args()
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.combinacoes import CombinacaoAnalise, _barras_de_pilar
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.tqs import portico_rsx as pr
    with open(a.pickle, "rb") as fh:
        d = pickle.load(fh)
    if a.vtn:
        snap, res, soma, total = d["snap"], d["res"], (10, 11, 12), (9,)
    else:
        snap, res = d.get("snap_enrijecido") or d["snap_principal"], d.get("res_enrijecido") or d["res_principal"]
        soma, total = (2, 3, 4), (1,)
    f_por, f_rsx, _f_bar = pr.arquivos(a.pasta)
    por = pr.ler_por(f_por.read_bytes())
    casos_rsx = pr.ler_rsx(f_rsx, len(por.barras))
    t_soma, t_1 = _pontas_tqs(por, casos_rsx, soma), _pontas_tqs(por, casos_rsx, total)
    comb = CombinacaoAnalise("verticais", cb.CARACTERISTICA,
                             tuple((c, 1.0) for c in ("PP", "Permanente", "Variável")), "diag")
    est: dict = {}
    for e in cm.esforcos_de_pilares(snap, res, [comb]):
        if e.estacao in ("base", "topo"):
            est.setdefault((e.pilar, e.lance), {})[e.estacao] = (e.cota, e.Mx, e.My)
    barras = _barras_de_pilar(snap)
    linhas = []
    for (pid, la), v in est.items():
        nome = d["nomes"].get(pid, pid)
        if "base" not in v or "topo" not in v or nome in a.sem:
            continue
        p0 = snap.no(barras[(pid, la)][0].no_i)
        z0, z1 = v["base"][0], v["topo"][0]
        ms, m1 = _m_lance(t_soma, p0.x, p0.y, z0, z1), _m_lance(t_1, p0.x, p0.y, z0, z1)
        if ms is None or m1 is None:
            continue
        me = sorted((max(abs(v[k][1]) for k in v), max(abs(v[k][2]) for k in v)))
        linhas.append((nome, z1, me, ms, m1))
    for i, eixo in enumerate(("menor", "maior")):
        piso = META * max(r[4][i] for r in linhas)
        def rel(e, t):
            return abs(e - t) / max(abs(t), piso)
        fora_e = [r for r in linhas if rel(r[2][i], r[4][i]) > META]
        fora_t = [r for r in linhas if rel(r[3][i], r[4][i]) > META]
        fora_s = [r for r in linhas if rel(r[2][i], r[3][i]) > META]
        folga = [r for r in fora_e if abs(r[2][i] - r[4][i]) <= META * max(abs(r[4][i]), piso) + abs(r[4][i] - r[3][i])]
        print(f"eixo {eixo}: {len(linhas)} lances; Estructo × caso 1 fora {len(fora_e)}; soma dos casos do TQS × caso 1"
              f" fora {len(fora_t)}; Estructo × soma fora {len(fora_s)}; dos {len(fora_e)}, {len(folga)} dentro com a"
              " folga |caso 1 − soma|")
        for r in sorted(fora_e, key=lambda r: (r[0], r[1])):
            print(f"   {r[0]:5s} topo {r[1]:6.2f}  E {r[2][i]:6.2f}  caso 1 {r[4][i]:6.2f}  soma {r[3][i]:6.2f}"
                  f"  {'folga' if r in folga else 'FORA'}")


if __name__ == "__main__":
    main()
