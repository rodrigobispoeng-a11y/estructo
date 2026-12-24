"""Ligação P1 do Modelo VI do TQS no pórtico × no superelemento, no mesmo ponto da planta (VI.11b2c10, D-2597).

Casa cada barra RIGID com inércia própria do FOR0001.POR, na cota da planta, com as do FOR<nnnn>MSE.GRE que chegam ao mesmo nó
do pilar, e imprime a razão das inércias. Só leitura.

    python tools/bench/p1_superelemento_tqs.py <FOR0001.POR> <FOR000nMSE.GRE> <cota em m>

Dados das obras ficam fora do repositório."""
from __future__ import annotations

import math
import sys
from pathlib import Path


def ligacoes(arquivo: str, cota: float) -> list[tuple]:
    """(nº da barra, ponto i, ponto j, seção, I) das barras RIGID com inércia própria na cota."""
    linhas = Path(arquivo).read_text(encoding="cp850").splitlines()
    i = next(k for k, t in enumerate(linhas) if t.startswith("NOS"))
    nos = {}
    for t in linhas[i + 1:i + 1 + int(linhas[i].split()[1])]:
        p = t.split()
        nos[int(p[0])] = tuple(float(v) for v in p[1:4])
    j = next(k for k, t in enumerate(linhas) if t.startswith("BARRAS"))
    achadas = []
    for t in linhas[j + 1:j + 1 + int(linhas[j].split()[1])]:
        p = t.split()
        a, c = nos[int(p[1])], nos[int(p[2])]
        if p[3] != "2" or len(p) <= 25 or abs(a[2] - cota) > 0.01 or abs(c[2] - cota) > 0.01:
            continue
        achadas.append((int(p[0]), a[:2], c[:2], p[4], float(p[5:][-9])))
    return achadas


def main(argv: list[str]) -> None:
    por, mse = ligacoes(argv[0], float(argv[2])), ligacoes(argv[1], 0.0)
    print(f"{len(por)} ligações no pórtico, {len(mse)} no superelemento")
    for n, a, c, s, inercia in por:
        for m, _b, no, r, outra in mse:
            if min(math.dist(a, no), math.dist(c, no)) < 0.011 and inercia > 0 and abs(outra / inercia - 1) < 0.15:
                print(f"nó {no}: pórtico {n} (seção {s}) I {inercia:.4e} | superelemento {m} (seção {r}) I {outra:.4e} | "
                      f"razão {outra / inercia:.4f}")


if __name__ == "__main__":
    main(sys.argv[1:])
