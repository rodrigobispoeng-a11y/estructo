# 20/12/2026 23h00 UTC — VI.11d2c: grelha de 6 graus do TQS e laje até a face do pilar girado

- D-2404: `tqs.rsx_grelha` lê o .RSX/.GRE de 6 graus por nó do TQS V26 (modelo VI); os roteiros de
  `tools/bench/` voltam a comparar barra a barra a grelha da EST-OP-TRANS-5.
- D-2405: critério `grelha_laje_alem_do_eixo_ate_pilar` (padrão 1): linha da laje segue do eixo da viga até a face
  do pilar girado que contém a face oposta da viga, com RIGID ao pilar, como no FOR0006M.GRE. V5 da Cobertura à
  direita do P8: +6,08 → −1,50 tf (TQS −1,65). Teste: `tests/test_grelha_laje_alem_do_eixo_ate_pilar_d2405.py`.
- Pendente: cordas do canto da laje com RIGID ao pilar (V7 Cobertura 8,8 × 6,0 tf); V7 do Piso 2 no P8; momentos dos
  pilares do Ático; placar TRANS-5 e TRANS-16 no notebook com este código.
