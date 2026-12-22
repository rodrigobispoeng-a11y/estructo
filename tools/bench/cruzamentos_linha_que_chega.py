"""Cruzamentos de linhas de laje a até 6 cm da face dos pilares nos .GRE do TQS, com ou sem nó, e se a linha da face
atravessa o pilar ou só chega a ele (VI.11b2c2, D-2536, 22/12/2026). Lê a grelha de 3 e a de 6 graus (modelo VI).

Difere de `cruzamentos_face_gre.py` (que parte dos apoios G11 e só lê a de 3 graus): parte do nó da face, que tem de um
lado a barra RIGID (seção 1) e do outro a ponta plastificada de 1 cm.

Uso (na pasta do repositório; as pastas do TQS só são lidas):
    python tools/bench/cruzamentos_linha_que_chega.py <pasta do edifício no TQS> [<outra pasta> ...]
Os dados das obras ficam fora do repositório (só no /tmp ou no material privado).
"""
from __future__ import annotations

import collections
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

TOL = 1e-3


def cruzamentos(gre: Path, ate: float = 0.0605) -> list[tuple]:
    """[(face (x, y), distância à face, tem nó, atravessa o pilar)] do .GRE, sem repetição."""
    from estructo.tqs import rsx_grelha as rg
    topo = rg.ler_gre(gre.read_bytes())
    nos, vizinhas = topo.nos, collections.defaultdict(list)
    for b in topo.barras.values():
        vizinhas[b.no_i].append(b)
        vizinhas[b.no_f].append(b)
    laje = [(nos[b.no_i], nos[b.no_f], b) for b in topo.barras.values() if b.secao != 1]
    saida = set()
    for k, barras in vizinhas.items():
        if not any(b.secao == 1 for b in barras):
            continue
        a = nos[k]
        for ponta in (b for b in barras if b.secao != 1):
            c = nos[ponta.no_f if ponta.no_i == k else ponta.no_i]
            if abs(abs(a[0] - c[0]) + abs(a[1] - c[1]) - 0.01) > 0.002:
                continue
            eixo = 0 if abs(a[0] - c[0]) > 0.005 else 1
            outro, sentido = 1 - eixo, 1 if c[eixo] > a[eixo] else -1

            def na_linha(p, q, a=a, outro=outro) -> bool:
                return abs(p[outro] - a[outro]) < TOL and abs(q[outro] - a[outro]) < TOL
            atravessa = any(na_linha(p, q) and -2.2 < min((p[eixo] - a[eixo]) * sentido, (q[eixo] - a[eixo]) * sentido) < -0.15
                            for p, q, _b in laje)
            for p, q, b in laje:
                d = (p[eixo] - a[eixo]) * sentido
                if abs(p[eixo] - q[eixo]) > 1e-4 or not 1e-4 < d <= ate:
                    continue
                if not min(p[outro], q[outro]) - 1e-4 <= a[outro] <= max(p[outro], q[outro]) + 1e-4:
                    continue
                aqui = [n for n in (b.no_i, b.no_f) if abs(nos[n][outro] - a[outro]) < TOL]
                com_no = any(na_linha(nos[z.no_i], nos[z.no_f]) for n in aqui for z in vizinhas[n] if z is not b)
                saida.add(((round(a[0], 3), round(a[1], 3)), round(d, 4), com_no, atravessa))
    return sorted(saida)


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    for pasta in argv:
        for gre in sorted(Path(pasta).glob("*/FOR*M.GRE")):
            for face, d, com_no, atravessa in cruzamentos(gre):
                print(f"{Path(pasta).name} · {gre.parent.name} · face {face} · {100 * d:.1f} cm · "
                      f"{'COM NÓ' if com_no else 'sem nó'} · {'atravessa' if atravessa else 'chega'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
