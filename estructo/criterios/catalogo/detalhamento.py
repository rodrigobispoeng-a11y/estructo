"""Critérios do catálogo: Detalhamento: bitolas disponíveis.

Item 8 da revisão de otimização (24/11/2026): o catálogo de `estructo.criterios` fica em um arquivo por
categoria; o pacote soma os arquivos na ordem de `catalogo.ARQUIVOS`. Sem Qt.
"""
from __future__ import annotations

from estructo.criterios.base import DefinicaoCriterio
# P.8a: bitolas que o detalhamento pode usar (preferência do escritório; na Central fica em Preferências do usuário e
# em Armações, com escopo escritório). Padrão: todos os diâmetros nominais de barras CA-50 da NBR 7480:2022 mais o fio
# de 5,0 mm do CA-60 (o muro, `muros.BITOLAS_MURO`, não usa o Ø5; o MuroCalc não tem o 22; o SapataCalc usa de 8 a 32).
# Opções: todas as bitolas nominais da NBR 7480 de barras e fios. Editável pelo escritório.
from estructo.desenho.ferros import BITOLAS as _BITOLAS_7480

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("bitolas_disponiveis", "Bitolas disponíveis para o detalhamento (mm)", "Detalhamento",
                      (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0), 0.0, 0.0, "adimensional",
                      "NBR 7480:2022 (diâmetros nominais)", ("escritório",), ("detalhamento de armaduras",),
                      tipo="lista", opcoes=tuple(sorted(set(_BITOLAS_7480["50A"]) | set(_BITOLAS_7480["60A"])))),
    # pedido do Eng. Rodrigo de 26/11/2026 23h16 Cuiabá: nos níveis dos detalhes (fundação, térreo...), a opção de
    # escrever só as iniciais (FUN, TER, TIP, COB); `modelo.iniciais_do_nivel`
    DefinicaoCriterio("detalhamento_nome_nivel", "Detalhamento: nome dos níveis dos pavimentos", "Detalhamento",
                      "Nome sem a numeração (01-TERREO → TERREO)", 0.0, 0.0, "adimensional",
                      "critério do escritório (desenho; EO.5, entrega real da OBRA-3)",
                      ("escritório", "edifício"), ("detalhamento de armaduras",), tipo="escolha",
                      opcoes=("Nome sem a numeração (01-TERREO → TERREO)", "Nome completo",
                              "Iniciais (FUN, TER, TIP, COB)")),
)

# Categorias da Central em que cada critério aparece (sem entrada: só «Gerais»).
ELEMENTOS: dict[str, tuple[str, ...]] = {
    "bitolas_disponiveis": ("Armações", "Preferências do usuário"),   # P.8a
    "detalhamento_nome_nivel": ("Armações", "Pilares", "Desenho"),
}
