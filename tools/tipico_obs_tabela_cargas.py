"""Põe o detalhe típico «Observações da tabela geral de cargas» (`estructo.desenho.tipico_obs_tabela_cargas`, planta de
cargas, 13/12/2026) na biblioteca padrão de detalhes típicos do escritório, que fica fora do repositório.

Uso: python tools/tipico_obs_tabela_cargas.py <biblioteca> <saída>

Troca o detalhe de mesmo nome e categoria, mantendo o id, ou o acrescenta no fim da categoria; grava compacto, como
`tools/tipico_furo_viga.py`.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import tipico_obs_tabela_cargas as to


def _furo():
    spec = importlib.util.spec_from_file_location("tipico_furo_viga_tool", Path(__file__).with_name("tipico_furo_viga.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def incluir(bib: dt.BibliotecaDetalhes) -> dt.DetalheTipico:
    novo = to.detalhe()
    for i, d in enumerate(bib.detalhes):
        if d.nome == novo.nome and d.categoria == novo.categoria:
            novo.id = d.id
            bib.detalhes[i] = novo
            break
    else:
        ultimo = max((i for i, d in enumerate(bib.detalhes) if d.categoria == novo.categoria), default=None)
        bib.detalhes.insert(len(bib.detalhes) if ultimo is None else ultimo + 1, novo)
    if novo.categoria not in bib.categorias:
        bib.categorias.append(novo.categoria)
    return novo


def main(biblioteca: str, saida: str) -> None:
    bib = dt.abrir(biblioteca)
    novo = incluir(bib)
    dt.gravar(bib, saida)
    _furo().compactar(saida)
    dt.abrir(saida)                                    # confere que a gravada abre
    print(f"{novo.nome} ({novo.categoria}) na biblioteca: {len(bib.detalhes)} detalhes")


if __name__ == "__main__":
    main(*sys.argv[1:3])
