## 17/12/2026 — VI.11z26: critério «PP da nervurada como o TQS» na grelha (D-2355)

- **Item:** obra-padrão × TQS, Piso 2 V4 vão 1 e V1 vão 4 (PP da L9 nervurada na grelha).
- **O que mudou:** critérios `grelha_pp_nervurada_tqs` (desligado) e `grelha_pp_nervurada_fator_total_tqs` (1,01);
  `cargas._pp_da_nervurada_tqs` (nervura pela laje média da célula com o vazio da tabela, faixa de borda com o resto do
  total); `FormaNervura.volume_vazio` (0 = sem tabela) e a leitura do INER da NERV no LDF.
- **Testes:** `tests/test_pp_nervurada_tqs_d2355.py` (cálculo à mão no caso do `test_grelha_nervurada`; LDF com INER).
- **Medido:** placar 57 com o critério: esforços 1592 → 1594/1596, reações 268/268 (256 ≤ 1 %). Sem o critério, nada muda.
- **Pendências:** decisão do fator 1,01 e de ligar o critério na validação; Piso 2 V1 vão 1; Transição V5 vão 1.
