"""Aço dos pilares entre duas rodadas do placar (CSV de `linhas_validar_obra.py`) e o que segue fora da meta de 10 % (D-3290).

Uso: python tools/bench/placar_aco_pilares.py antes.csv depois.csv [--fora]
`--fora` lista os lances ainda fora em `depois.csv`: TQS, Estructo, razão, λ e momento maior (TQS/Estructo).
"""
from __future__ import annotations

import argparse
import collections
import csv

META = 0.10


def ler(caminho: str) -> dict[tuple, dict]:
    linhas: dict[tuple, dict] = {}
    vezes: collections.Counter = collections.Counter()
    with open(caminho, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=";"):
            k = (r["area"], r["elemento"], r["vao"], r["grupo"], r["grandeza"])
            linhas[(*k, vezes[k])] = r
            vezes[k] += 1
    return linhas


def aco(linhas: dict, area: str | None = None) -> list[tuple[tuple, dict]]:
    return [(k, r) for k, r in linhas.items()
            if r["placar"].startswith("Aço") and r["dif_relativa"] and area in (None, k[0])]


def na_meta(r: dict) -> bool:
    return float(r["dif_relativa"]) <= META + 1e-12


def placar(linhas: dict, area: str | None = None) -> str:
    g = aco(linhas, area)
    return f"{sum(na_meta(r) for _, r in g)}/{len(g)}"


def _esforco(linhas: dict, k: tuple, inicio: str) -> str:
    for kk, r in linhas.items():
        if kk[:3] == k[:3] and kk[3] == "Esforços de cálculo" and kk[4].startswith(inicio):
            return f"{r['tqs'] or '—'}/{r['estructo'] or '—'}"
    return "—"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("antes")
    p.add_argument("depois")
    p.add_argument("--fora", action="store_true")
    a = p.parse_args()
    antes, depois = ler(a.antes), ler(a.depois)
    print(f"aço {placar(antes)} -> {placar(depois)}; pilares {placar(antes, 'Pilares')} -> {placar(depois, 'Pilares')}")
    mudou = collections.Counter((k[0], k[3]) for k in antes.keys() & depois.keys() if antes[k]["estructo"] != depois[k]["estructo"])
    print("linhas que mudaram:", dict(mudou), "; só numa das rodadas:", len(antes.keys() ^ depois.keys()))
    if a.fora:
        for k, r in sorted((x for x in aco(depois, "Pilares") if not na_meta(x[1])), key=lambda x: x[0][1:3]):
            t, e = float(r["tqs"]), float(r["estructo"])
            print(f"{k[1]:6} L{k[2]:3} {t:7.2f} {e:7.2f} {e / t if t else 0:5.2f}  λ {_esforco(depois, k, 'λ')}"
                  f"  Md {_esforco(depois, k, 'Md, eixo de maior')}  {k[4]}")


if __name__ == "__main__":
    main()
