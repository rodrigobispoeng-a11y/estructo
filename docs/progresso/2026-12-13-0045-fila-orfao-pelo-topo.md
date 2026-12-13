## 13/12/2026 — Fila: empilhado sobre PR fechado pelo topo vai para a main

Pedido do Eng. Rodrigo («organizar a fila de PRs para mesclar o máximo em menos tempo»). O #1503 entrou na main pelo
#1507 (pilha mesclada pelo topo) e foi fechado sem merge. O #1510, empilhado no ramo do #1503 e fora daquele lote,
ficou 1 h 30 órfão: o `_soltar_orfaos` só via ramos de PR mesclado. Na mesma rodada, o #1503 já fechado ainda foi ao
um a um e levou `fila-conflito`. Agora o `_mesclar` muda para a main a base dos PRs abertos sobre os de baixo que ele
fecha, e a fila se relê depois de mesclar (`_so_os_abertos`). Testes em `tests/test_fila_ci.py`.
