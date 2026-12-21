"""Todas as linhas comparadas de uma rodada do `validar_obra` num CSV (o relatorio.json só guarda as divergências).

VI.11c2v (21/12/2026, D-2430): medir antes × depois linha a linha (lição «conferir a linha ponto a ponto, não só a
contagem»), filtrando por área e grupo.

Uso (na pasta do repositório; os mesmos argumentos do validar_obra, mais o CSV e o filtro):
    python tools/bench/linhas_validar_obra.py <csv> [--grupo "Aço necessário"] -- <argumentos do validar_obra>
O CSV tem dados da obra: só no material privado, nunca no repositório.
"""
from __future__ import annotations

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    corte = argv.index("--")
    proprios, resto = argv[:corte], argv[corte + 1:]
    destino, grupo = proprios[0], ""
    if "--grupo" in proprios:
        grupo = proprios[proprios.index("--grupo") + 1]
    import validar_obra as vo
    from estructo.tqs import obra_real as ob
    original = ob.consolidar

    def consolidar(obra, areas, *a, **k):
        with open(destino, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["area", "elemento", "vao", "grupo", "grandeza", "unidade", "tqs", "estructo", "situacao"])
            for area, comps in areas.items():
                for c in comps:
                    for li in getattr(c, "linhas", ()):
                        if grupo and li.grupo != grupo:
                            continue
                        w.writerow([area, getattr(c, "nome", ""), li.vao if li.vao is not None else "", li.grupo, li.grandeza,
                                    li.unidade, "" if li.tqs is None else f"{li.tqs:.4f}",
                                    "" if li.estructo is None else f"{li.estructo:.4f}", li.situacao])
        return original(obra, areas, *a, **k)

    ob.consolidar = consolidar
    return vo.main(resto)


if __name__ == "__main__":
    raise SystemExit(main())
