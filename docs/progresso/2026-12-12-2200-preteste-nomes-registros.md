## 12/12/2026 — Fila: pré-teste sempre com os testes de nomes de obra e de registros

Pedido do Eng. Rodrigo («organizar a fila de PRs para mesclar o máximo em menos tempo»). Desde 11/12 um lote em cada
3 ou 4 caía só em `tests/test_sem_nomes_de_obras.py` (nome de obra de cliente ou de pasta privada em docs/duvidas e
docstrings: #1467, #1474, #1484, #1494) ou em `tests/test_registros_docs.py` (cabeçalho do diário: #1479). O
pré-teste não os escolhia (nenhum arquivo mudado os importa nem é citado por eles), então o erro só aparecia no lote,
que caía para todos e custava as rodadas de falhas. `tools/ci/afetados.py` agora junta `SEMPRE` a toda escolha
(segundos a mais no pré-teste). Teste em `tests/test_fila_ci.py`.
