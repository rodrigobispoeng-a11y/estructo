"""Os limites do deslocamento horizontal do edifício (S.11d e PRE.7). Sem Qt e sem depender da análise."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LimitesDeslocamento:
    """Deslocamento no topo até H/`topo` e entre pisos até Hi/`piso`."""
    topo: float
    piso: float
    norma: str


NBR_6118 = LimitesDeslocamento(1700.0, 850.0, "13.3, Tabela 13.3")
