"""T.7e: detalhar «só com as armaduras do TQS»: o que o desenho do TQS não dá fica de fora, nada é completado. Sem Qt.

Pedido do Eng. Rodrigo (30/12/2026): «uma opção de detalhamento exclusivo que considere apenas armaduras já detalhadas no
TQS, [...] mantendo exatamente as armaduras já existentes importadas». No detalhamento de sempre, o que falta no desenho
do TQS é completado pelo Estructo (o lance de pilar sem armadura fica com a de partida, o bloco de arranjo desconhecido
sai com a do Estructo, a laje espera a grelha). Dentro do bloco `coletando()` os detalhadores não completam nem calculam:
anotam aqui o elemento que ficou de fora ou incompleto, e quem pediu mostra a lista
(`aplicacoes.origem_armaduras.detalhar_so_tqs`).
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

FORA, INCOMPLETO = "fora", "incompleto"


@dataclass(frozen=True)
class Falta:
    """Um elemento que não saiu (`FORA`) ou saiu sem alguma parte (`INCOMPLETO`) só com a armadura do TQS."""
    situacao: str
    tipo: str                 # «Pilares», «Vigas», «Lajes»…
    onde: str                 # o pavimento ("" no que é do edifício)
    nome: str
    motivo: str


class ErroSoTQS(ValueError):
    """O desenho do TQS não dá o detalhe do elemento sem completar com a armadura do Estructo."""


_FALTAS: ContextVar[list | None] = ContextVar("faltas_so_tqs", default=None)


@contextmanager
def coletando():
    """Enquanto dura o bloco, só entra o que o TQS desenhou; devolve a lista das `Falta` anotadas."""
    faltas: list[Falta] = []
    ficha = _FALTAS.set(faltas)
    try:
        yield faltas
    finally:
        _FALTAS.reset(ficha)


def ativo() -> bool:
    return _FALTAS.get() is not None


def anotar(situacao: str, tipo: str, onde: str, nome: str, motivo: str) -> None:
    faltas = _FALTAS.get()
    if faltas is not None:
        falta = Falta(situacao, tipo, onde, nome, motivo)
        if falta not in faltas:
            faltas.append(falta)
