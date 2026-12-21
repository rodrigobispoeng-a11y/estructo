"""Barras do pórtico espacial do TQS numa região de um piso, com os esforços de um caso (VI.11d2c, D-2405).

Para comparar barra a barra o pórtico em Modelo VI (vigas, lajes e RIGID) do TQS com o do Estructo junto de um pilar:
lista as barras com as duas pontas na caixa (x, y) e na cota (± 0,6 m; DZ=… muda a faixa, para pegar os lances de pilar), com os nós, o tipo do _BAR.LST e
(N, Vy, Vz, T, My, Mz) das duas pontas em tf e tf·m, nos eixos locais do TQS (`estructo.tqs.portico_rsx`).
Sem argumento de caso, só lista os títulos dos casos.

Uso (na pasta do repositório):
    python tools/bench/portico_tqs_regiao.py <pasta do edifício TQS> [caso 1-based cota xmin xmax ymin ymax]
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def main(argv: list[str]) -> None:
    from estructo.tqs import portico_rsx as pr

    achados = pr.arquivos(argv[0])
    if achados is None:
        raise SystemExit("sem FOR*.POR e FOR*.RSX em ESPACIAL")
    por_p, rsx_p, bar_p = achados
    por = pr.ler_por(por_p.read_bytes())
    tipos = pr.ler_tipos(bar_p.read_bytes()) if bar_p else {}
    if len(argv) < 7:
        for i, t in enumerate(por.titulos, 1):
            print(f"{i:3d} {t}")
        return
    caso, cota = int(argv[1]), float(argv[2])
    x0, x1, y0, y1 = map(float, argv[3:7])
    casos = pr.ler_rsx(rsx_p, len(por.barras))
    esf = casos[caso - 1]
    print(f"{por_p.name}, caso {caso}: {por.titulos[caso - 1] if caso <= len(por.titulos) else '?'}")

    def dentro(n):
        x, y, z = por.nos[n]
        return x0 <= x <= x1 and y0 <= y <= y1 and abs(z - cota) <= float(os.environ.get("DZ", "0.6"))

    for b, (ni, nj) in sorted(por.barras.items()):
        if not (dentro(ni) and dentro(nj)):
            continue
        a, c = por.nos[ni], por.nos[nj]
        e = esf[b - 1]
        print(f"{b:6d} {tipos.get(b, '?')} {ni:6d}({a[0]:.3f};{a[1]:.3f};{a[2]:.2f}) → {nj:6d}({c[0]:.3f};{c[1]:.3f};{c[2]:.2f})"
              f"  i {' '.join(f'{v:8.3f}' for v in e[:6])}  j {' '.join(f'{v:8.3f}' for v in e[6:])}")


if __name__ == "__main__":
    main(sys.argv[1:])
