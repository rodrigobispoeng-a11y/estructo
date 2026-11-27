"""Mapas de cores das tensões nos visualizadores do pilar (critério `pilares_mapa_cores_tensoes`).

Os nomes são as opções do critério: 0 Estructo (claro ao petróleo, a identidade do Conceito A), 1 Viridis, 2 Turbo, 3 Inferno,
4 Cividis e 5 Magma (mapas que vêm com o pyqtgraph, MIT; perceptualmente uniformes, salvo o Turbo).
"""
from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtGui import QColor

from estructo_ui.tema import CORES

NOMES = ("Estructo", "Viridis", "Turbo", "Inferno", "Cividis", "Magma")


def mapa(indice: float) -> pg.ColorMap:
    """ColorMap do índice do critério (fora da faixa: o padrão)."""
    k = int(indice) if 0 <= int(indice) < len(NOMES) else 0
    if k == 0:
        return pg.ColorMap([0.0, 0.35, 0.7, 1.0], [QColor("#EEF6F4"), QColor("#9FD3C9"), QColor(CORES.petroleo),
                                                    QColor(CORES.petroleo_escuro)])
    return pg.colormap.get(NOMES[k].lower())


def indice_do_criterio(sobrescritas=(), norma: str = "NBR 6118:2023 + Emenda 2026", *,
                       chave: str = "pilares_mapa_cores_tensoes", **escopo) -> int:
    """Índice do mapa no critério `chave` (tensões da seção ou, U.12g, `pilares_mapa_cores_superficie`)."""
    from estructo.criterios import valor_efetivo

    nome = valor_efetivo(chave, sobrescritas, norma, **escopo).valor
    return NOMES.index(nome) if nome in NOMES else 0
