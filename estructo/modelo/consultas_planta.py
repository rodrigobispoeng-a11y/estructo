"""Consultas sobre a planta de um pavimento (Ver › Consultar, thread «Interface e funções», 15/11/2026). Sem Qt.

«Área e CG»: a área em planta e o centro de gravidade de cada elemento escolhido, pela mesma geometria que a planta
desenha (`planta.figuras_da_planta`: o contorno de cada figura, menos os furos dela), e o conjunto somado. A conta é
a de `geometria.propriedades_planas` (Green e Steiner). Elementos sem área em planta (eixos, textos, cotas) ficam de
fora e são listados à parte.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from estructo.geometria import propriedades_planas as pp
from estructo.unidades import formatar_numero


@dataclass(frozen=True)
class AreaDoElemento:
    elemento_id: str
    tipo: str
    nome: str
    propriedades: pp.PropriedadesPlanas


def area_e_cg(edificio, pavimento_id: str, ids: Iterable[str]) -> tuple[list[AreaDoElemento], list[str]]:
    """(elementos com área, ids escolhidos sem área em planta). Só a camada ativa do pavimento."""
    from estructo import planta as pl
    ids = list(dict.fromkeys(ids))
    figuras = {f.elemento_id: f for f in pl.figuras_da_planta(edificio, pavimento_id, "Nenhum")
               if f.camada == "ativo" and f.contornos}
    achados, sem_area = [], []
    for ident in ids:
        f = figuras.get(ident)
        if f is None:
            sem_area.append(ident)
            continue
        try:
            achados.append(AreaDoElemento(ident, f.tipo, f.titulo or f.nome, pp.de_regiao(f.contornos, f.furos)))
        except ValueError:
            sem_area.append(ident)
    return achados, sem_area


def _n(valor: float, casas: int) -> str:
    return formatar_numero(valor, casas)


def linhas_area_e_cg(achados: list[AreaDoElemento]) -> list[tuple[str, str]]:
    """Linhas (rótulo, valor) da janela de resultado: uma por elemento e o total com o CG do conjunto."""
    linhas = [(f"{a.nome} ({a.tipo.lower()})", f"A = {_n(a.propriedades.area, 4)} m²; CG = "
               f"({_n(a.propriedades.xg, 3)}; {_n(a.propriedades.yg, 3)}) m") for a in achados]
    if len(achados) > 1:
        total = pp.combinar(a.propriedades for a in achados)
        linhas.append(("Total", f"A = {_n(total.area, 4)} m²; CG = ({_n(total.xg, 3)}; {_n(total.yg, 3)}) m"))
    return linhas


def linhas_inercia(p: pp.PropriedadesPlanas) -> list[tuple[str, str]]:
    """Linhas (grandeza, valor) da «Inércia por pontos»: área, CG, inércias no CG e principais."""
    i1, i2, alfa = p.principais
    return [("Área", f"{_n(p.area, 4)} m²"),
            ("CG (x; y)", f"({_n(p.xg, 3)}; {_n(p.yg, 3)}) m"),
            ("Ix (eixo paralelo a x pelo CG)", f"{_n(p.ix, 6)} m⁴"),
            ("Iy (eixo paralelo a y pelo CG)", f"{_n(p.iy, 6)} m⁴"),
            ("Ixy (produto de inércia no CG)", f"{_n(p.ixy, 6)} m⁴"),
            ("I1 (principal maior)", f"{_n(i1, 6)} m⁴"),
            ("I2 (principal menor)", f"{_n(i2, 6)} m⁴"),
            ("α (de x ao eixo de I1, anti-horário)", f"{_n(alfa, 2)}°")]
