"""Placar das VIGAS (reações, esforços, aço) a partir do pickle do `diag_vigas_obra.py`, sem a rodada inteira
(VI.11z16, 16/12/2026). Serve para medir uma mudança do comparador ou do dimensionamento em segundos.

As grandezas só das vigas (o «maior |T|» do D-1881 é o das vigas; no relatório do `validar_obra` é o mesmo, porque
as linhas de vigas têm grandeza própria).

Uso (na pasta do repositório):
    python tools/bench/diag_vigas_obra.py <pasta TQS> --guardar /tmp/vigas.pkl V1
    python tools/bench/placar_vigas_pickle.py /tmp/vigas.pkl <pasta TQS> [--fora]
"""
from __future__ import annotations

import argparse
import os
import pickle
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pickle")
    ap.add_argument("pasta")
    ap.add_argument("--fora", action="store_true", help="lista as linhas fora da meta")
    a = ap.parse_args()
    from estructo.tqs import comparar_vigas as cv
    from estructo.tqs import placar as pl
    with open(a.pickle, "rb") as fh:
        dados = pickle.load(fh)
    comps = []
    for planta in cv.plantas_com_resultados(a.pasta):
        vigas = dados.get(planta.strip().upper())
        if vigas is None:
            continue
        vg, rg, _ = cv.ler_planta(a.pasta, planta)
        tev, _ = cv.ler_tev_planta(a.pasta, planta)
        proc = SimpleNamespace(vigas=vigas)
        cs, _av = cv.comparar_pavimento(vg, proc, rg, tev=tev)
        for c in cs:
            c.nome = f"{planta} · {c.nome}"
        comps += cs
    placar, fora = pl.calcular({"Vigas": comps})
    for g in placar:
        if g.n:
            print(f"{g.grandeza:16s} ≤1 % {g.faixas[0]:4d}  1–5 % {g.faixas[1]:4d}  5–10 % {g.faixas[2]:4d}  "
                  f">10 % {g.faixas[3]:4d}  dentro {g.dentro_meta}/{g.n}")
    if a.fora:
        for f in fora:
            print(f"  {f.grandeza:14s} {f.elemento:22s} vão {f.vao}  {f.linha:60s} T {f.tqs:8.2f}  E {f.estructo:8.2f}"
                  f"  {100 * f.diferenca:5.1f} %")


if __name__ == "__main__":
    main()
