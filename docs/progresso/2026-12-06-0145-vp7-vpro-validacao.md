## 06/12/2026 — VP.7 calculadora protendida × V-PRO na V1 do EST-VPRO

Thread «Igualar a calculadora protendida ao V-PRO». Saída do V-PRO-TQS 26.8 lida no notebook (0003_VPRO.XML,
0003_VPR.DAT, VPROCRT.DAT; nada copiado para o repositório, só números de oráculo nos testes) e quatro rodadas feitas
pelo Eng. Rodrigo no TQS (εcs = 0; φ = 0; relaxação baixa; original devolvido e conferido).

- Perda progressiva (`vigacalc.protensao_calculo`): Tabela 8.4 também para RN (`Parametros.relaxacao`, padrão RB);
  `perdas` aceita `mg_dif` na carga (σc,p0g com toda a permanente). `vpro.parametros_vpro` usa RN como o V-PRO.
  Parcelas iguais às das rodadas a 3 %; P∞ no meio 410,97 × 415,71 kN (o V-PRO não desconta de novo o encurtamento
  elástico; mantido o desconto, a favor da segurança).
- ELU (`vpro._mrd`, `_as_elu`): ativa com P∞ sem Δσp e γf·N no centroide; MRd no meio 161,7 × 162,57 kN·m; cabo no
  centroide com γp = 0,9 (As,sup no apoio 0,94 × 0,795 cm², a favor da segurança).
- Normal do pórtico no ELS, no ato e no ELU; esforços do ELS separados (`VigaVPro.n`, `n_pp`, `n_els`, `mg_els`,
  `mq_els`); ato da V1 a 1 % do V-PRO (σ, Rtd, As,sup 0,89 × 0,90 cm²).
- Tabelas de flexão por face como o V-PRO (Msd só da face, xLN e MRd próprios).
- Achado de entrada: o V-PRO recebe do TQS o pórtico com engastamento parcial (momento negativo nos apoios); a
  comparação de 05/12 usava a avulsa biapoiada.
- Testes: `tests/test_vpro_vp7.py`. Pendências: viga do modelo ainda sem N (diagrama da viga não traz o normal);
  regra exata do V-PRO no apoio; VP.6 e ELS-W.
