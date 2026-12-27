"""Selecionar o conjunto pela peça (MET.26, pedido do Eng. Rodrigo de 25/12/2026: «selecionar uma peça qualquer e selecionar a ferramenta
"selecionar conjunto" deve marcar todas as peças que são anexadas»). Sem Qt.

Anexada é a peça que sai da fábrica junto: a soldada pelas soldas de fábrica ou de peça composta e, na tesoura e no pilar treliçado das
macros, as barras da mesma treliça. Os parafusos que prendem qualquer uma delas vêm junto. A solda de obra e o parafuso não emendam dois
conjuntos: a viga parafusada no pilar é outro conjunto.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pecas_soldadas as ps

TRELICAS = (cj.TESOURA, cj.PILAR)


def trelicas(edificio) -> list[set[str]]:
    """As barras de cada treliça que as macros lançaram: uma tesoura repetida em cinco pórticos são cinco."""
    existem = {b.id for b in edificio.barras_metalicas}
    grupos: dict[tuple[str, str], set[str]] = {}
    for c in edificio.conjuntos_metalicos:
        if c.tipo in TRELICAS:
            for chave, ident in c.barras.items():
                if ident in existem:
                    grupos.setdefault((c.id, chave.rpartition("|")[0]), set()).add(ident)
    return list(grupos.values())


@dataclass(frozen=True)
class Anexadas:
    """As peças de um ou mais conjuntos."""
    ids: frozenset[str] = frozenset()
    pecas: int = 0                    # perfis e chapas
    parafusos: int = 0                # grupos
    conjuntos: int = 0                # os que têm mais de uma peça
    individuais: int = 0              # as peças escolhidas em que nada se solda

    @property
    def texto(self) -> str:
        def n(k: int, um: str, varios: str) -> str:
            return f"{k} {um if k == 1 else varios}"
        itens = n(self.pecas, "peça", "peças") + (f" e {n(self.parafusos, 'grupo de parafusos', 'grupos de parafusos')}" if self.parafusos else "")
        if not self.conjuntos:
            return "Peça individual: nada está soldado nela" if self.individuais == 1 else f"{self.individuais} peças individuais: nada está soldado nelas"
        soltas = f", {n(self.individuais, 'delas individual', 'delas individuais')}" if self.individuais else ""
        return f"{n(self.conjuntos, 'conjunto', 'conjuntos')}: {itens}{soltas}"


def anexadas(edificio, ids: Iterable[str], pegas: dict | None = None) -> Anexadas:
    """As peças dos conjuntos a que as escolhidas pertencem. O grupo de parafusos escolhido vale pelas peças que ele prende. Vazio quando
    nenhuma é peça de aço. `pegas`: as de `pegas_dos_parafusos`, já lidas."""
    todas, ids = ps.pecas(edificio), set(ids)
    pegas = pegas_dos_parafusos(edificio) if pegas is None else pegas
    comeco = {i for i in ids if i in todas} | {i for g, presas in pegas.items() if g in ids for i in presas}
    if not comeco:
        return Anexadas()
    grupos = [set(c.ids) for c in ps.conjuntos(edificio)] + trelicas(edificio)
    dentro: set[str] = set()
    conjuntos = individuais = 0
    for i in sorted(comeco):
        if i in dentro:
            continue
        novo, cresceu = {i}, True
        while cresceu:                                   # a chapa soldada na barra da tesoura leva a tesoura
            juntos = novo.union(*(g for g in grupos if g & novo))
            cresceu, novo = len(juntos) > len(novo), juntos
        dentro |= novo
        conjuntos, individuais = conjuntos + (len(novo) > 1), individuais + (len(novo) == 1)
    parafusos = {g for g, presas in pegas.items() if presas & dentro}
    return Anexadas(frozenset(dentro | parafusos), len(dentro), len(parafusos), conjuntos, individuais)


def pegas_dos_parafusos(edificio) -> dict[str, set[str]]:
    """{grupo de parafusos: as peças que ele prende}."""
    if not edificio.parafusos_metalicos:
        return {}
    from estructo.geometria.pecas_de_aco import lendo, pegas
    with lendo(edificio):
        return {g.id: {i for x in pegas(edificio, g) for i in x.ids} for g in edificio.parafusos_metalicos}


class ConjuntoMarcado:
    """O conjunto que está em vermelho nas telas: vale enquanto a seleção for exatamente ele."""

    def __init__(self) -> None:
        self.ids: frozenset[str] = frozenset()

    def e_a_selecao(self, ids) -> bool:
        return bool(self.ids) and frozenset(ids) == self.ids
