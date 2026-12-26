"""Vigas protendidas (Fase W, PLANEJAMENTO 11, G13, D-280 e D-284). Sem Qt.

Monocordoalha engraxada, pós-tração sem aderência. O cálculo e o detalhamento dos cabos vêm do VigaCalc (repositório
FNSvigas) em `vigacalc/`, sem mudança; este pacote traduz o modelo do Estructo para o motor e devolve a armadura
passiva ao módulo de vigas de concreto armado (`estructo/vigas/`), para que a passiva saia no mesmo detalhe das vigas
validadas (pedido do Eng. Rodrigo, 23/11/2026). Depende de `estructo/vigas/`, nunca o contrário.
"""
