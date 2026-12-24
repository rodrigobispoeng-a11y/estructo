## 24/12/2026 — VI.11e3s1: carga nos cruzamentos da faixa junto da viga, conferida

- A regra que faltava é a da D-2498 (VI.11c3k, PR #2097): em cada cruzamento de barras maciças cada uma leva a metade. Sem código novo aqui.
- Conferido com a VI.11e3s e a VI.11c3k juntas, contra o FOR0003M.GRE do Piso 1 dos dois modelos-padrão:
  - geometria (laje lisa com capitéis): barras com carga diferente na 3.ª casa, 309 → 78; a faixa junto da viga vai de 0,1083 para 0,106 tf/m de
    peso próprio, igual ao TQS. As 78 que sobram estão descritas na D-2498 (75 junto do pilar e dentro dele, e a ponta de 1 cm de uma nervura);
  - lajes (seis bidirecionais, uma com furo): nenhuma barra diferente, antes e depois.
- Aço da laje lisa quase não muda: positivo 32 de 34 faixas a até 2 % do FAP (as mesmas 2 acima, +75,5 % e +3,5 %) e negativo 102 de 102 a
  até 2 % do FAN.

Testes: 469 de nervuradas, cisalhamento e cargas passam com os dois PRs juntos. Roteiros: `tools/bench/cargas_gre_planta.py`,
`positivo_faixas_tqs.py` e `negativo_faixas_tqs.py`.

Pendências: nenhuma.
