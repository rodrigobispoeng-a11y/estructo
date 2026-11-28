"""Cadastra um detalhe típico paramétrico (P.6h3b) na biblioteca de detalhes típicos do escritório, a partir de uma região
de um DXF do escritório e de um arquivo de configuração (região, escala, trocas de texto por campos, tabelas, blocos de
texto); a configuração pode ser uma lista, um detalhe por item (o modelo em partes, P.6h8d).

Uso: python tools/tipico_de_dxf.py <desenho.dxf> <config.json> <biblioteca.estructo-detalhes.json>

O DXF e a configuração são do escritório e não vão para o repositório (dados de cliente). Um detalhe de mesmo nome e
categoria na biblioteca é substituído.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from estructo.desenho import detalhes_tipicos as dt  # noqa: E402
from estructo.desenho import tipico_parametrico as tp  # noqa: E402


def main(dxf: str, config: str, biblioteca: str) -> None:
    dados = json.loads(Path(config).read_text(encoding="utf-8"))
    for c in dados if isinstance(dados, list) else [dados]:      # P.6h8d: um modelo em várias partes
        _cadastrar(dxf, c, biblioteca)


def _cadastrar(dxf: str, c: dict, biblioteca: str) -> None:
    det = tp.de_regiao_dxf(dxf, tuple(c["caixa"]), c["nome"], c["categoria"], int(c["escala"]), c.get("unidade", "cm"),
                           [tuple(t) for t in c.get("trocas", [])], c.get("tabelas", []), c.get("descricao", ""),
                           [tuple(r) for r in c.get("cinza_claro", [])], c.get("condicionais", []),
                           c.get("blocos", []), c.get("estacas_planta", []), c.get("alturas", []))
    bib = dt.abrir(biblioteca) if Path(biblioteca).exists() else dt.BibliotecaDetalhes()
    if det.categoria not in bib.categorias:
        dt.criar_categoria(bib, det.categoria)
    antigo = next((d for d in bib.detalhes if d.nome == det.nome and d.categoria == det.categoria), None)
    if antigo is not None:
        det.id = antigo.id
        dt.substituir(bib, det)
    else:
        dt.adicionar(bib, det)
    dt.gravar(bib, biblioteca)
    print(f"{det.nome}: {len(det.primitivas)} primitivas, {len(det.anotacoes)} anotações, campos "
          f"{sorted(tp.campos_do_detalhe(det))}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
