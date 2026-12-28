"""Os símbolos de solda no desenho (MET.41): um + por conjunto soldado, no centro de gravidade dele. Sem Qt.

As telas pedem as `marcas`, desenham e acham a que está sob o cursor. O símbolo se escolhe pelo id de uma solda, como qualquer peça, e apagá-lo
desfaz todas as soldas dele (`separar`).
"""
from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from estructo.geometria import simbolo_de_solda as sb
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_soldadas as ps

RAIO_PX = 9.0                                         # o clique no símbolo


@dataclass(frozen=True)
class MarcaDeSolda:
    id: str                                           # a primeira das soldas
    ponto: tuple[float, float, float]                 # m
    soldas: frozenset[str]
    pecas: tuple[str, ...]
    obra: bool = False
    nomes: tuple[str, ...] = field(default=(), compare=False)

    @property
    def lista(self) -> str:
        return ", ".join(self.nomes[:4]) + (f" e mais {len(self.nomes) - 4}" if len(self.nomes) > 4 else "")

    @property
    def texto(self) -> str:
        return f"{'Solda de obra' if self.obra else 'Solda do conjunto'}: {self.lista}"


def marcas(edificio) -> list[MarcaDeSolda]:
    if not edificio.soldas_metalicas:
        return []
    grupos = sb.grupos(edificio.soldas_metalicas)
    todas, saida = ps.pecas(edificio), []
    for g, ponto in zip(grupos, sb.lugares(edificio, grupos)):
        pecas = tuple(i for i in dict.fromkeys(i for s in g for i in s.ids) if i in todas)
        if ponto is not None and len(pecas) > 1:
            saida.append(MarcaDeSolda(g[0].id, ponto, frozenset(s.id for s in g), pecas, all(s.uniao == ps.OBRA for s in g),
                                      tuple(todas[i][1].nome for i in pecas)))
    return saida


def na_tela(simbolos: Iterable[MarcaDeSolda], projetar: Callable, q, raio: float = RAIO_PX) -> MarcaDeSolda | None:
    """O símbolo sob o ponto `q` da tela. `projetar`: ponto do edifício → (x, y), ou None fora da vista."""
    achados = [(math.dist(p, q), k, m) for k, m in enumerate(simbolos) if (p := projetar(m.ponto)) is not None]
    d, _k, m = min(achados, default=(math.inf, 0, None))
    return m if d <= raio else None


def separar(edificio, ids: Iterable[str]):
    """Apaga os símbolos escolhidos: as peças de cada um deixam de estar soldadas e ficam no lugar. None se não há símbolo na escolha."""
    soldas = sb.soldas_do_simbolo(edificio, ids)
    if not soldas:
        return None
    dif = ps.separar(edificio, soldas)
    return cm.Diferenca(f"Apagar solda{'s' if len(soldas) > 1 else ''} e separar as peças", dif.edificio_id, alterados=dif.alterados, apagados=dif.apagados)
