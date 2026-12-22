## 17/12/2026 — FA.4: a seta na lista dos Itens da pasta troca a prévia

Pedido do Eng. Rodrigo (17/12/2026 8h41 Cuiabá): «navegar com a seta entre os desenhos na árvore deve também alternar a
prévia na tela principal».

O que mudou: `navegador.PainelItens` mostra a prévia do item corrente quando ele muda pelo teclado (seta, Home, End,
PgUp, PgDn), como o clique; com a seta presa, só o item em que parou (`ATRASO_PREVIA_SETA`, 80 ms). A lista carregada
pelo programa e o clique do mouse ficam como antes. A árvore Edifícios já seguia a seleção pelo teclado.

Testes: `tests/test_previa_pela_seta_fa4.py`; `tests/test_detalhes_arvore_p7i.py` passa.
