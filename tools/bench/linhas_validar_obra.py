"""Todas as linhas comparadas de uma rodada do `validar_obra` num CSV (o relatorio.json só guarda as divergências).

VI.11c2v (21/12/2026, D-2430): medir antes × depois linha a linha (lição «conferir a linha ponto a ponto, não só a
contagem»), filtrando por área e grupo. VI.11c2x: com a grandeza do placar, a folga/arredondamento e a diferença
relativa (D-1881) de cada linha, para achar as linhas de cada faixa sem refazer a conta do placar. VI.11c3f: e o
critério da linha (a folga das 3 casas, D-2354/D-2493, sai no texto).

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
    from estructo.tqs import placar as pl
    original = ob.consolidar

    def consolidar(obra, areas, *a, **k):
        with open(destino, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["area", "elemento", "vao", "grupo", "grandeza", "unidade", "tqs", "estructo", "situacao",
                        "placar", "folga", "dif_relativa", "criterio"])
            maiores: dict = {}
            for area, comps in areas.items():
                for c in comps:
                    for li in getattr(c, "linhas", ()):
                        if li.tqs is not None and pl.grandeza(area, li.grupo, li.grandeza):
                            for nome_g, v in pl.escalas_da_linha(li):
                                chave = (area, li.grupo, nome_g)
                                maiores[chave] = max(maiores.get(chave, 0.0), v)
            for area, comps in areas.items():
                for c in comps:
                    for li in getattr(c, "linhas", ()):
                        if grupo and li.grupo != grupo:
                            continue
                        g = pl.grandeza(area, li.grupo, li.grandeza) or ""
                        folga = abs(getattr(li, "folga", 0.0) or 0.0) + abs(getattr(li, "arredondamento", 0.0) or 0.0)
                        dr = ""
                        if g and li.tqs is not None and li.estructo is not None and li.situacao in ("dentro", "fora"):
                            maior = maiores[(area, li.grupo, li.grandeza)]
                            dr = f"{pl.diferenca_relativa(li.estructo, li.tqs, maior, folga):.5f}"
                        w.writerow([area, getattr(c, "nome", ""), "" if li.vao is None else li.vao, li.grupo,
                                    li.grandeza, li.unidade, "" if li.tqs is None else f"{li.tqs:.4f}",
                                    "" if li.estructo is None else f"{li.estructo:.4f}", li.situacao, g,
                                    f"{folga:.4f}" if folga else "", dr, getattr(li, "criterio", "")])
        return original(obra, areas, *a, **k)

    ob.consolidar = consolidar
    return vo.main(resto)


if __name__ == "__main__":
    raise SystemExit(main())
