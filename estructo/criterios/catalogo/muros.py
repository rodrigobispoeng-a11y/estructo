"""Critérios do catálogo: Muros de arrimo.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio, _B_ESC, _MUROS

_CORTINAS = ("dimensionamento de cortinas",)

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
    # P.6h2 (D-600): cortina de estacas pelo motor do MuroCalc; os padrões do `new_criteria_cortina` do app (D-138, D-155)
    DefinicaoCriterio("cortinas_metodo_ficha", "Cortinas: método da ficha", "Cortinas de estacas", "Completo", 0.0, 0.0,
                      "adimensional", "Das cap. 9; Bowles cap. 13 (MuroCalc, D-138)", _B_ESC, _CORTINAS, tipo="escolha",
                      opcoes=("Completo", "Maior entre completo e Blum", "Blum")),
    DefinicaoCriterio("cortinas_seguranca", "Cortinas: segurança da ficha", "Cortinas de estacas",
                      "FS no passivo (Kp/Fp)", 0.0, 0.0, "adimensional", "Padfield e Mair, CIRIA 104 (MuroCalc, D-66, "
                      "D-138)", _B_ESC, _CORTINAS, tipo="escolha", opcoes=("FS no passivo (Kp/Fp)", "γ na ficha")),
    DefinicaoCriterio("cortinas_fp", "Cortinas: FS sobre o passivo (Fp)", "Cortinas de estacas", 1.5, 1.0, 3.0,
                      "adimensional", "Padfield e Mair, CIRIA 104 (MuroCalc, D-138)", _B_ESC, _CORTINAS),
    DefinicaoCriterio("cortinas_gama_ficha", "Cortinas: γ na ficha (ficha × γ)", "Cortinas de estacas", 1.4, 1.0, 2.0,
                      "adimensional", "Das; Bowles (MuroCalc, D-66)", _B_ESC, _CORTINAS),
    DefinicaoCriterio("cortinas_provisoria", "Cortinas: cortina provisória (sem ELS-W)", "Cortinas de estacas", True,
                      0.0, 0.0, "adimensional", "MuroCalc, D-155", _B_ESC, _CORTINAS, tipo="sim/não"),
    DefinicaoCriterio("cortinas_desloc_limite", "Cortinas: deslocamento do topo máximo (fração de H)",
                      "Cortinas de estacas", 1.0 / 200.0, 0.0, 0.05, "adimensional", "MuroCalc, D-77, D-147", _B_ESC,
                      _CORTINAS),
    DefinicaoCriterio("cortinas_ei_fator", "Cortinas: fator da rigidez EI = fator·Ec·Ic da estaca",
                      "Cortinas de estacas", 0.7, 0.1, 1.0, "adimensional", "MuroCalc, D-138 (analogia NBR 6118, 15.7.3)",
                      _B_ESC, _CORTINAS),
    # P.6h8 (D-686 b): as fases da cortina atirantada pelo gerador do app (`tirantes.gerar_fases`, item 8.47)
    DefinicaoCriterio("cortinas_folga_fase_tirante", "Cortinas: escavação abaixo da linha antes de instalar o tirante",
                      "Cortinas de estacas", 0.5, 0.0, 3.0, "comprimento",
                      "MuroCalc, item 8.47 (não normativo); NBR 11682:2009, 8.3 g (descer só depois de protender)",
                      _B_ESC, _CORTINAS),
    # FR.9a (França 9505, D-1244): tabela de pré-dimensionamento da estronca pela reação da laje por metro de cortina;
    # só sugestão na tela do cálculo, não muda cálculo nem prancha
    DefinicaoCriterio("cortinas_estronca_limite", "Cortinas: reação por metro até a qual basta a estronca (sugestão)",
                      "Cortinas de estacas", 35.0 * 9.80665, 0.0, 5000.0, "forca_por_comprimento",
                      "procedimento França 9505 (35 tf/m; D-1244)", _B_ESC, _CORTINAS),
    DefinicaoCriterio("cortinas_vh_limite", "Cortinas: reação por metro até a qual bastam a VH e a VL (sugestão)",
                      "Cortinas de estacas", 40.0 * 9.80665, 0.0, 5000.0, "forca_por_comprimento",
                      "procedimento França 9505 (40 tf/m; D-1244)", _B_ESC, _CORTINAS),
    DefinicaoCriterio("cortinas_estronca_secao", "Cortinas: seção sugerida da estronca (b×h, cm)",
                      "Cortinas de estacas", "50×25", 0.0, 0.0, "adimensional", "procedimento França 9505 (D-1244)",
                      _B_ESC, _CORTINAS, tipo="texto"),
    DefinicaoCriterio("cortinas_vh_secao", "Cortinas: seção sugerida da viga horizontal VH (b×h, cm)",
                      "Cortinas de estacas", "25×25", 0.0, 0.0, "adimensional", "procedimento França 9505 (D-1244)",
                      _B_ESC, _CORTINAS, tipo="texto"),
    DefinicaoCriterio("cortinas_vl_secao", "Cortinas: seção sugerida da viga de ligação VL (b×h, cm)",
                      "Cortinas de estacas", "25×25", 0.0, 0.0, "adimensional", "procedimento França 9505 (D-1244)",
                      _B_ESC, _CORTINAS, tipo="texto"),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "muros_gama_sat": ("Muros",),                                      # P.6c7c
    "muros_sobrecarga_minima": ("Muros",),                             # D-450
    **{c: ("Muros",) for c in ("muros_fs_tombamento", "muros_fs_deslizamento", "muros_e_max")},   # P.6c8a
    **{c: ("Muros",) for c in ("cortinas_metodo_ficha", "cortinas_seguranca", "cortinas_fp", "cortinas_gama_ficha",
                               "cortinas_provisoria", "cortinas_desloc_limite", "cortinas_ei_fator",
                               "cortinas_folga_fase_tirante", "cortinas_estronca_limite", "cortinas_vh_limite",
                               "cortinas_estronca_secao", "cortinas_vh_secao", "cortinas_vl_secao")},   # P.6h2, P.6h8, FR.9a
}
