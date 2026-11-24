"""Critérios do catálogo: Muros de arrimo.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio, _B_ESC, _MUROS

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("muros_gama_sat", "Muros: γsat padrão do aterro", "Muros de arrimo", 20.0, 10.0, 30.0,
                      "peso_especifico", "Godoy (1972), areia medianamente compacta; D-271", _B_ESC, _MUROS),
    # D-450 (decisão do Eng. Rodrigo, 21/11/2026): sobrecarga mínima no aterro; abaixo dela, aviso na Central
    DefinicaoCriterio("muros_sobrecarga_minima", "Muros: sobrecarga mínima no aterro (abaixo dela, aviso)",
                      "Muros de arrimo", 20.0, 0.0, 100.0, "pressao", "Prática usual para aterro com tráfego; D-450",
                      _B_ESC, _MUROS),
    # P.6c8a: estabilidade do muro isolado (motor do MuroCalc), os padrões do `new_criteria` do app
    DefinicaoCriterio("muros_fs_tombamento", "Muros: FS mínimo ao tombamento", "Muros de arrimo", 2.0, 1.0, 5.0,
                      "adimensional", "NBR 11682:2009 (MuroCalc, D-07)", _B_ESC, _MUROS),
    DefinicaoCriterio("muros_fs_deslizamento", "Muros: FS mínimo ao deslizamento", "Muros de arrimo", 1.5, 1.0, 5.0,
                      "adimensional", "NBR 11682:2009 (MuroCalc, D-07)", _B_ESC, _MUROS),
    DefinicaoCriterio("muros_e_max", "Muros: e/B máximo da resultante na base (1/6 = base toda comprimida)",
                      "Muros de arrimo", 1.0 / 6.0, 0.0, 0.5, "adimensional",
                      "Hipótese conservadora do MuroCalc (D-02 do app)", _B_ESC, _MUROS),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "muros_gama_sat": ("Muros",),                                      # P.6c7c
    "muros_sobrecarga_minima": ("Muros",),                             # D-450
    **{c: ("Muros",) for c in ("muros_fs_tombamento", "muros_fs_deslizamento", "muros_e_max")},   # P.6c8a
}
