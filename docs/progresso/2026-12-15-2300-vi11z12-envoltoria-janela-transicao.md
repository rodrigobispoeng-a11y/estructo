## 15/12/2026 — VI.11z12: envoltória dos 13 pontos da viga de transição na janela de ±L/24 (D-2336)

- Item: validação da obra-padrão (VI.11), Mk mín da V5 da Transição.
- Mudou: `dimensionamento.valor_na_janela` (mínimo/máximo da envoltória em [x − Δ/2; x + Δ/2] cortada no vão);
  `ParametrosViga.envoltoria_janela`, ligado por `processamento.parametros_da_viga` só na viga que recebe pilar que
  nasce, com o critério `vigas_envoltoria_janela` (padrão sim); usado no comparador (`comparar_vigas`, séries dos 13
  pontos) e na zona de negativos do apoio extremo (D-2305).
- Placar 43 (janela em todas as vigas): esforços 572 → 484, descartado. Placar 44 (só na transição): esforços 572 →
  576/588, o resto igual.
- Pendências: V4 no P5 (peso próprio da faixa de borda da nervurada L9 no .GRE, 0,206 tf/m, regra não achada); Tipo e
  Cobertura V5 no P16 (reações pequenas); Piso 2 V6 R mín P12.
