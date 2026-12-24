"""Critérios do catálogo: Pré-moldados (PRE.3, 24/12/2026). Sem Qt.

Só o que os Dados do edifício usam; coeficientes, içamento e desaprumo entram com as fatias que os calculam. Padrões e
diferenças para a NBR 9062:2017 na D-2781.
"""
from __future__ import annotations

from estructo.criterios.base import _DIM, DefinicaoCriterio

_G = "Pré-moldados"
_ESC = ("escritório", "edifício")

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("pre_moldados_fck_saque", "Pré-moldados: fck de saque e transporte, fração do fck final", _G,
                      0.30, 0.10, 1.0, "adimensional", "D-2781 (NBR 9062:2017, 8.2.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_fck_levantamento", "Pré-moldados: fck de levantamento, fração do fck final", _G,
                      0.70, 0.10, 1.0, "adimensional", "D-2781 (NBR 9062:2017, 8.2.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_fck_minimo_norma",
                      "Pré-moldados: fck automático de saque e levantamento nunca abaixo do mínimo da norma (15 MPa)",
                      _G, False, 0.0, 0.0, "adimensional", "NBR 9062:2017, 8.2.2.2; D-2781", _ESC, _DIM, tipo="sim/não"),
)

ELEMENTOS: dict[str, tuple[str, ...]] = {c.chave: ("Pré-moldados",) for c in CRITERIOS}
