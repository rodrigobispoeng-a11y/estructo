"""Junta folhas DXF emitidas num DXF só, uma linha por pavimento (pedido do Eng. Rodrigo, 19/12/2026, OBRA-15).

Uso:
    python tools/juntar_folhas_dxf.py <saída.dxf> --grupo "PAVIMENTO TÉRREO=a.dxf,b.dxf" --grupo "..." [--folga 50]

Cada folha entra inteira (o espaço do modelo dela, com camadas, estilos, tipos de linha e blocos, pelo `Importer` do
ezdxf), deslocada para a sua linha: os grupos de cima para baixo, na ordem dada, e as folhas de cada grupo da esquerda
para a direita, na ordem dada, com `--folga` (unidades do DXF) entre elas. Acima de cada linha, o nome do grupo.
Só lê as folhas; grava só a saída.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ALTURA_TITULO = 0.04             # do maior lado da maior folha, para o texto do grupo


def juntar(saida: str, grupos: list[tuple[str, list[str]]], folga: float = 50.0) -> dict:
    import ezdxf
    from ezdxf import bbox
    from ezdxf.addons import Importer
    from ezdxf.math import Matrix44
    destino = ezdxf.new("R2018", setup=True)
    fontes = {}
    for _nome, arquivos in grupos:
        for a in arquivos:
            if a not in fontes:
                doc = ezdxf.readfile(a)
                cx = bbox.extents(doc.modelspace(), fast=True)
                if not cx.has_data:
                    raise ValueError(f"{a}: folha vazia")
                fontes[a] = (doc, cx)
                if "$INSUNITS" in doc.header:
                    destino.header["$INSUNITS"] = doc.header["$INSUNITS"]
    alt_max = max(cx.size.y for _d, cx in fontes.values())
    lado = max(max(cx.size.x, cx.size.y) for _d, cx in fontes.values())
    h_tit = ALTURA_TITULO * lado
    msp = destino.modelspace()
    destino.layers.add("GRUPOS-FOLHAS", color=7) if "GRUPOS-FOLHAS" not in destino.layers else None
    resumo, y = {}, 0.0
    for nome, arquivos in grupos:
        y_linha = y - alt_max
        x = 0.0
        for a in arquivos:
            doc, cx = fontes[a]
            antes = {e.dxf.handle for e in msp}
            imp = Importer(doc, destino)
            imp.import_modelspace()
            imp.import_tables()
            imp.finalize()
            m = Matrix44.translate(x - cx.extmin.x, y_linha - cx.extmin.y + (alt_max - cx.size.y), 0)
            for e in [e for e in msp if e.dxf.handle not in antes]:
                try:
                    e.transform(m)
                except (NotImplementedError, AttributeError):        # entidade que não se transforma: mover
                    e.translate(*m.get_row(3)[:3])
            x += cx.size.x + folga
        msp.add_text(nome, height=h_tit, dxfattribs={"layer": "GRUPOS-FOLHAS"}).set_placement(
            (0.0, y + h_tit * 0.8))
        resumo[nome] = [Path(a).name for a in arquivos]
        y = y_linha - folga - 2.5 * h_tit
    destino.saveas(saida)
    return resumo


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("saida")
    ap.add_argument("--grupo", action="append", required=True, help='"NOME=folha1.dxf,folha2.dxf"')
    ap.add_argument("--folga", type=float, default=50.0)
    a = ap.parse_args(argv)
    grupos = []
    for g in a.grupo:
        nome, _, lista = g.partition("=")
        grupos.append((nome.strip(), [p.strip() for p in lista.split(",") if p.strip()]))
    r = juntar(a.saida, grupos, a.folga)
    for nome, arqs in r.items():
        print(f"{nome}: {', '.join(arqs)}")
    print(f"gravado {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
