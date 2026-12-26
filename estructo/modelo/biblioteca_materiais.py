"""Biblioteca padrão de materiais e os materiais que um edifício usa (IU.10, 29/11/2026).

Antes ficava na janela Materiais (`estructo_ui/janelas/materiais.py`); veio para o domínio para o edifício-modelo
(`tools/exemplo_3d.py`) e qualquer projeto novo abrirem com os materiais cadastrados sem passar pela tela.
Valores: fck e fyk nominais, γ do concreto armado (NBR 6118:2023, 8.2.2) e do aço (8.3.3), categorias da NBR 7480.
"""
from __future__ import annotations

import math

from estructo.modelo import Edificio, Material
from estructo.normas import materiais_6118 as n


def concreto(fck: float) -> Material:
    """Concreto C<fck> com γ do concreto armado (NBR 6118:2023, 8.2.2) e o agregado padrão do modelo."""
    return Material(f"C{fck:g}", "concreto", float(fck), None, n.PESO_ESPECIFICO_CONCRETO_ARMADO,
                    origens={"peso_especifico": "NBR 6118 8.2.2 (concreto armado)"})


def aco(categoria: str) -> Material:
    """Aço passivo da NBR 7480 (fyk pela categoria) com γ da NBR 6118:2023, 8.3.3."""
    return Material(categoria, "aço passivo", n.CATEGORIAS_ACO[categoria], None, n.PESO_ESPECIFICO_ACO,
                    agregado="", origens={"resistencia": f"{categoria} (NBR 7480)",
                                          "peso_especifico": "NBR 6118 8.3.3"})


def biblioteca_padrao() -> list[Material]:
    """C25, C30, C35, C40, CA-50 e CA-60, cada um com id próprio (cópia nova a cada chamada)."""
    return [concreto(25), concreto(30), concreto(35), concreto(40), aco("CA-50"), aco("CA-60")]


BIBLIOTECA_PADRAO = tuple(biblioteca_padrao())


def fcks_do_edificio(edificio: Edificio) -> list[float]:
    """fck (MPa) que o edifício usa: o dos elementos, dos pilares e das fundações, as diferenças por planta e o dos
    protendidos (só se alguma planta for protendida), sem repetir, em ordem crescente."""
    valores = [edificio.fck, edificio.fck_pilares, edificio.fck_fundacoes]
    for pav in edificio.pavimentos:
        valores += [pav.fck, pav.fck_pilares]
        if pav.protendido:
            valores.append(edificio.fck_protendidos)
        from estructo.modelo.elementos import viga_protendida
        if any(viga_protendida(v) for v in getattr(pav, "vigas", [])):
            valores.append(edificio.fck_vigas_protendidas)
    return sorted({float(v) for v in valores if isinstance(v, (int, float)) and math.isfinite(v) and v > 0})


def materiais_do_projeto(edificios: list[Edificio]) -> list[Material]:
    """A biblioteca padrão mais um concreto para cada fck dos edifícios que não esteja nela (C27, C45...)."""
    materiais = biblioteca_padrao()
    for e in edificios:
        for fck in fcks_do_edificio(e):
            if not any(m.tipo == "concreto" and m.resistencia == fck for m in materiais):
                materiais.append(concreto(fck))
    concretos = sorted((m for m in materiais if m.tipo == "concreto"), key=lambda m: m.resistencia)
    return concretos + [m for m in materiais if m.tipo != "concreto"]
