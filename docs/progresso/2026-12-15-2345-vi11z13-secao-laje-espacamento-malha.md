## 15/12/2026 — VI.11z13: seção das barras de laje maciça com b = espaçamento da malha, como o TQS (D-2337)

- Item: validação da obra-padrão (VI.11), reações das vigas.
- Mudou: `grelha.largura(..., malha=True)` dá meio espaçamento também do lado que termina num pilar e do lado com a
  paralela longe; `_viga_alem(..., pilar=True)`; critério `grelha_largura_secao_malha` (padrão 1). Roteiro
  `tools/bench/secoes_laje_grelha.py` (b das barras de laje do .GRE do TQS × grelha do Estructo).
- Placar 45: reações até 1 % 201 → 224, > 10 % 2 → 0, meta D-1880 266/268; esforços até 1 % 1205 → 1238; o resto
  igual.
- Pendências: bordo livre e furo na maciça V26 (hipótese da D-2337); V4 no P5 (PP da faixa de borda da nervurada L9);
  Piso 2 V6 R mín P12.
