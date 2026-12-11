## 11/12/2026 — CAL.9 calibração do detalhamento: parte dos positivos corrida pelo apoio (D-2000)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.9 (fila da CAL.8).
- Mudou: `vigas.armacao._juntar_positivos` devolve as peças que ficaram e os apoios emendados; `_juntar_parte_positivos`
  corre a menor quantidade pelo apoio quando a bitola é igual e a quantidade difere (critério
  `vigas_juntar_parte_positivos`, `ParametrosArmacao.juntar_parte_positivos`).
- Corrigido: `vigas.processamento._suspensoes` pula a viga recusada (sem armação), que derrubava o global da OBRA-3 R02.
- Medido (nuvem): OBRA-2 e OBRA-3 R02 com o mesmo peso nas vigas com armadura do TQS; só a V802 da OBRA-2 muda
  (496,8 → 494,9 kg). A V118 da OBRA-3 não é mais 4/2; o TQS sobrepõe as barras do balanço no P21.
- Testes: `tests/test_parte_positivos_cal9_d2000.py` (barras à mão: 4/2 ø10 em vãos de 4 m → 2 ø10 C=839 + 2 ø10
  C=420; 2 520 → 2 518 cm; 4/2/4 com e sem 12 m; bitola, quantidade igual, 12 m, só porta-estribo, emenda, fundo);
  `tests/test_suspensao_viga_sem_armacao.py`.
- Ok visual do Eng. Rodrigo em 11/12/2026 17h12 UTC («Aprovar como está»). Fila: 30φ do TQS nos apoios internos (decisão); estribos cortados nas cargas concentradas.
