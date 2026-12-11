## 11/12/2026 — pré-teste só em PR com base na main

Recomendação da thread «Destravar a fila de lotes», adotada: às 20h58 UTC a pilha VI.5 da OBRA-9 (6 PRs empilhados)
recebeu push junto e rodou 6 pré-testes (12 dos 20 jobs hospedados); as partes do lote de 13 PRs esperaram 16 min por
um runner. O empilhado vai no lote junto com o PR de baixo, e o pré-teste dele repetia quase todo o do de baixo (afetados
pela pilha inteira). Agora o job `pre-teste` só roda em PR com base `main`; a `fila-pr` continua em todos.
Falha própria do empilhado aparece no lote, e as rodadas de falhas acham o culpado.
