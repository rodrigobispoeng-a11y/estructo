## 28/11/2026 — PG.6 e PG.7: prioridade ociosa e pórtico das mesas uma vez

- PG.6 (D-980, cartão do Eng. Rodrigo, 20h18 Cuiabá: «Prioridade ociosa»): `processos_trabalho.baixar_prioridade`
  põe os processos de trabalho em `IDLE_PRIORITY_CLASS` (nice 19 fora do Windows). A linha de cálculo do processo
  principal fica na normal (segura o GIL da janela de andamento). Nota das Configurações › Processos do global
  atualizada. Teste `test_processo_de_trabalho_na_prioridade_ociosa`.
- PG.7 `grelha.mesas_guardadas()`: dentro do global (e do pórtico no processo de trabalho), o pórtico das mesas sai
  uma vez por edifício e critérios (chave sem o id do `Criterio`) e é só lido. Teste
  `test_portico_das_mesas_uma_vez_no_global_mesma_grelha` (uma geração para duas grelhas, mesmo hash da grelha).

Guilherme-Anna, nuvem: serial 518 → 513 s, 2 processos 293 → 290 s (o ganho do PG.7 é pequeno: o PG.1 já tirou o
grosso do pórtico das mesas). Impressão digital igual à do PG.5 com 1 e com 2 processos.
