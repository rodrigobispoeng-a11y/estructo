"""Tabelas de elementos da planta de trabalho (J.10, pendência do G05A; PLANEJAMENTO 5.3). Sem Qt.

Três tabelas (pilares, vigas, lajes) tiradas do modelo, na planta pedida, em unidades internas (m, m²): a tela
converte e formata (ADR-0001, conversões só nas bordas). Os valores são os do tipo (a edição em "Todas"); a coluna
"exceções" conta as ocorrências da planta que têm valor próprio para o elemento (H.3), para a tabela mostrar que elas
existem sem repetir o elemento em cada ocorrência.

Cada linha leva o ID do elemento, para a seleção cruzada com a árvore, a planta, o 3D e o painel.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from estructo.geometria.poligonos import area, comprimento
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt

TABELAS = ("pilares", "vigas", "lajes")


@dataclass(frozen=True)
class Linha:
    elemento_id: str
    valores: tuple[Any, ...]


# (chave, título); a unidade e a conversão de cada coluna ficam na tela
COLUNAS: dict[str, tuple[tuple[str, str], ...]] = {
    "pilares": (("nome", "Nome"), ("x", "x"), ("y", "y"), ("b", "b"), ("h", "h"), ("forma", "Forma"),
                ("nasce", "Nasce em"), ("morre", "Morre em"), ("excecoes", "Exceções")),
    "vigas": (("nome", "Nome"), ("b", "b"), ("h", "h"), ("dfs", "DFS"), ("comprimento", "Comprimento"),
              ("excecoes", "Exceções")),
    "lajes": (("nome", "Nome"), ("tipo", "Tipo"), ("h", "h"), ("rebaixo", "Rebaixo"), ("area", "Área"),
              ("furos", "Furos"), ("excecoes", "Exceções")),
}


def _ocorrencias_com_excecao(elemento, pavimento_id: str) -> int:
    excecoes = elemento.excecoes if isinstance(elemento.excecoes, dict) else {}
    contadas = 0
    for texto, campos in excecoes.items():
        lida = pt.ler_chave(texto)
        if lida is not None and lida[0] == pavimento_id and campos:
            contadas += 1
    return contadas


def area_liquida(laje) -> float:
    """Área em planta da laje (m²): contorno menos os furos (fórmula do polígono, `poligonos.area`)."""
    return max(area(laje.contorno) - sum(area(f) for f in laje.furos), 0.0)


def linhas(edificio, pavimento_id: str, tabela: str) -> list[Linha]:
    """Linhas da tabela na planta `pavimento_id` (vazia se a planta não é deste edifício)."""
    if tabela not in TABELAS:
        raise KeyError(f"tabela desconhecida: {tabela}")
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None) if edificio is not None else None
    if pav is None:
        return []
    if tabela == "pilares":
        nomes = {p.id: p.nome for p in edificio.pavimentos}
        saida = []
        for pilar in edificio.pilares:
            lance = el.lance_no_nivel(edificio, pilar, pavimento_id, preferir="chega")    # D-590
            if lance is None:
                continue
            h = lance.b if pilar.forma == "Circular" else lance.h      # K.2e1: no circular, b = h = Ø (D-81)
            saida.append(Linha(pilar.id, (pilar.nome, pilar.x, pilar.y, lance.b, h, pilar.forma,
                                          nomes.get(pilar.nasce_pavimento_id, ""),
                                          nomes.get(pilar.morre_pavimento_id, ""),
                                          _ocorrencias_com_excecao(pilar, pavimento_id))))
        return saida
    if tabela == "vigas":
        return [Linha(v.id, (v.nome, v.b, v.h, v.dfs, comprimento(v.pontos), _ocorrencias_com_excecao(v, pavimento_id)))
                for v in pav.vigas]
    return [Linha(lj.id, (lj.nome, lj.tipo, lj.espessura, lj.rebaixo, area_liquida(lj), len(lj.furos),
                          _ocorrencias_com_excecao(lj, pavimento_id)))
            for lj in pav.lajes]
