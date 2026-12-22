## 15/12/2026 — VI.11z11: pilar que nasce em viga na grelha da transferência pela normal do pórtico (D-2335)

- Item: validação da obra-padrão (VI.11), V7 no P8 da Transição.
- Mudou: `pilares_do_modelo.portico_resolvido` resolve o pórtico duas vezes quando há pilar que nasce em viga: a
  segunda com a grelha da transferência carregada pela normal do pilar no pórtico enrijecido da primeira, como o
  FOR*M.GRE do TQS (`transferencia._com_pilares_em_laje(normais=...)`). Critério `grelha_transferencia_normal_portico`
  (padrão 1). Roteiros: `tools/bench/carga_pilar_nascendo.py` (normal × FCZ do .GRE), `tools/bench/cargas_barras_regiao.py`
  (q das barras da grelha × .GRE) e as cargas distribuídas no `diag_grelha_regiao.py`.
- Placar 42 (`obra-padrao/placar42`): reações 257 → 258/268, cisalhamento 288 → 290, esforços 570 → 572, pilares 506 →
  507, VTN 498 → 499.
- Pendências: V4 no P5 (peso próprio da nervurada L9 no .GRE uniforme por tipo de barra: nervura 0,126 = 0,411 tf/m² ×
  0,61 / 2; faixa de borda 0,206, regra ainda não achada; o permanente é p × faixa tributária); Transição V5 Mk mín
  (o pórtico do TQS dá −11,2 tf·m no ponto 1 como o Estructo, a VGESFS dá −15,6: fonte não achada); Tipo/Cobertura V5
  no P16.
