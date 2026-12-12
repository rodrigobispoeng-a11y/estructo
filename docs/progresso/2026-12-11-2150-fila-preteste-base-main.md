## 11/12/2026 — pré-teste só em PR com base na main

Recomendação da thread «Destravar a fila de lotes», adotada: às 20h58 UTC a pilha VI.5 da OBRA-9 (6 PRs empilhados)
recebeu push junto e rodou 6 pré-testes (12 dos 20 jobs hospedados); as partes do lote de 13 PRs esperaram 16 min por
um runner. O empilhado vai no lote junto com o PR de baixo, e o pré-teste dele repetia quase todo o do de baixo (afetados
pela pilha inteira). Agora o job `pre-teste` só roda em PR com base `main`; a `fila-pr` continua em todos.
Falha própria do empilhado aparece no lote, e as rodadas de falhas acham o culpado.

Também (mesmo dia, 22h UTC): o #1331 e o #1438 ficaram fora dos lotes com CI verde. O lote empilhado das 21h08
caiu só porque o de baixo (20h58) caiu pelo import sobrando do #1443; os membros do de cima ficaram marcados vermelhos
sem rodada de falhas e, empilhados, nunca vão um a um. Agora lote empilhado vermelho com o de baixo vermelho (ou ainda
rodando) não marca os membros: eles voltam ao próximo lote (`fila.lote_de_baixo_nao_verde`). Os dois PRs receberam a
main para sair da marca antiga.

E (22h30 UTC): no lote verde das 21h53, o squash do #1412 e do #1432 deixou o #1417, o #1444, o #1445 e o #1453 (de
cima nas pilhas) em conflito com a main (405), com a árvore do lote verde. Agora uma pilha inteira num lote verde entra
pelo topo, que contém os de baixo; `_mesclar` muda a base dele, mescla e fecha os de baixo (`fila.pelo_topo`). De baixo
que não está contido no de cima (commit depois) segue um a um, como antes.

12/12/2026 01h55 UTC: este PR ficou fora de todo lote desde 23h («conflito com a main ou com o lote») e, no passo um a
um, o update-branch dele devolvia 403 («without `workflows` permission», o ramo muda testes.yml) e derrubava a fila em
toda rodada: os PRs seguintes da vez (#1419, #1421, #1427, #1433) nunca recebiam `fila-conflito`. A main foi trazida
para o ramo com push próprio (a árvore do lote fica igual à do ramo) e o 403 agora só é registrado e a fila segue.
