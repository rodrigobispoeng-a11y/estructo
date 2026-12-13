## 13/12/2026 — PG.53: vigas refeitas e trocadas pelo pórtico nos processos de trabalho

Item: PG.53 (frente «processamento quase instantâneo»; ranking de desempenho de 12/12, etapa das vigas).

O que mudou
- `execucao_global`: com processos, as plantas com pilar que nasce em viga (S.13c, refeitas com o pórtico) e a troca
  do ELU das vigas pelo pórtico (D-379) saem do processo principal e vão aos processos de trabalho, uma tarefa por
  planta (`_refazer_no_processo`, `_trocar_no_processo`). O pórtico vai empacotado uma vez; cada processo o desempacota
  uma vez. As chamadas são as mesmas do serial; a protendida e o erro da planta continuam no processo principal, e a
  planta que não refaz continua com a troca pelo pórtico, como antes.
- Medida (OBRA-3 R02, 3 processos, nuvem de 4 núcleos, sem perfilador, memória dos lances desligada): linha do tempo
  da etapa mostrava 20 s seriais (duas plantas refeitas 7,2 + 5,7 s e três trocas 7,1 s) com os 3 processos parados.
  Main: global 174,0 / 169,2 s (vigas 46,8 / 46,2). PG.53: 164,6 / 156,2 s (vigas 39,1 / 36,1). Texto normalizado
  do resultado igual (sha 2fbfd33f9cf1) nas quatro rodadas.

Pendências
- O pórtico ainda roda sozinho num processo enquanto os outros dois esperam (OBRA-3: ~13 s); a flecha em paralelo
  (~7 s) começa só depois da troca.
