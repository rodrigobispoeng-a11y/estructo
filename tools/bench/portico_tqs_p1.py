"""Ligações P1 do pórtico do TQS numa cota: as barras de material RIGID com inércia própria e comprimento fictício
(o «cotovelo» perpendicular das vigas que só estão no pórtico no Modelo VI; VI.11d2f, D-2440), lidas do FOR<nnnn>.POR.

Uso: python tools/bench/portico_tqs_p1.py <FOR0001.POR> <cota em m>
"""
from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str]) -> None:
    linhas = Path(argv[0]).read_text(encoding="latin-1").splitlines()
    cota = float(argv[1])
    i = next(k for k, t in enumerate(linhas) if t.startswith("NOS"))
    nos = {}
    for t in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]:
        p = t.split()
        nos[int(p[0])] = tuple(float(v) for v in p[1:4])
    j = next(k for k, t in enumerate(linhas) if t.startswith("BARRAS"))
    for t in linhas[j + 1:j + 1 + int(linhas[j].split()[1])]:
        p = t.split()
        a, c, material, secao, resto = int(p[1]), int(p[2]), p[3], p[4], p[5:]
        if abs(nos[a][2] - cota) > 0.01 or abs(nos[c][2] - cota) > 0.01 or material != "2" or len(resto) <= 20:
            continue
        x = resto[-9:]           # I, I, (J, J), …, comprimento fictício
        print(f"P1 {p[0]} {a}{nos[a][:2]} → {c}{nos[c][:2]} seção {secao} I {x[0]} {x[1]} J {x[2]} L {x[6]}")


if __name__ == "__main__":
    main(sys.argv[1:])
