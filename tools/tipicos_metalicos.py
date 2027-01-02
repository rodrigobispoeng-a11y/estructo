"""Põe na biblioteca padrão de detalhes típicos do escritório, que fica fora do repositório, as fixações das telhas, da Isotelha e do Isofachada e os detalhes do
steel deck (`estructo.aplicacoes.metalica_tipicos_da_biblioteca`, AS.2z7).

Uso: python tools/tipicos_metalicos.py <biblioteca> <saída>

O detalhe de mesmo nome e categoria é trocado, com o id dele; os outros ficam. A obra dos cortes do steel deck é o mezanino de `tools/bench/capturar_as9g.py`."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools"), str(RAIZ / "tools" / "bench")]

from estructo.desenho import detalhes_tipicos as dt  # noqa: E402


def detalhes() -> list[dt.DetalheTipico]:
    from capturar_as9g import piso

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_steel_deck as dk
    from estructo.aplicacoes import metalica_tipicos_da_biblioteca as tb
    from estructo.modelo import conjuntos_metalicos as cj
    p, e = piso()
    for c in e.conjuntos_metalicos:
        if c.tipo == cj.AREA:                                # a borda no eixo das vigas: a laje vai até a ponta da mesa
            c.parametros["borda"] = cj.ATE_A_MESA
            c.pontos = [(min(max(x, 0.0), 12.0), y, z) for x, y, z in c.pontos]
    return [*tb.das_telhas(), *tb.do_steel_deck(md.montar(e, p.criterios).o, dk.areas(e))]


def incluir(bib: dt.BibliotecaDetalhes, novos) -> None:
    for d in novos:
        k = next((i for i, x in enumerate(bib.detalhes) if (x.nome, x.categoria) == (d.nome, d.categoria)), None)
        if k is None:
            bib.detalhes.append(d)
        else:
            d.id = bib.detalhes[k].id
            bib.detalhes[k] = d
        if d.categoria not in bib.categorias:
            bib.categorias.insert(bib.categorias.index("Gerais") if "Gerais" in bib.categorias else len(bib.categorias), d.categoria)


def main(biblioteca: str, saida: str) -> None:
    from tipico_furo_viga import compactar
    bib, novos = dt.abrir(biblioteca), detalhes()
    antes = len(bib.detalhes)
    incluir(bib, novos)
    dt.gravar(bib, saida)
    compactar(saida)
    dt.abrir(saida)                                          # confere que a gravada abre
    print(f"{len(novos)} detalhes, {len(bib.detalhes) - antes} novos; a biblioteca tem {len(bib.detalhes)}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
