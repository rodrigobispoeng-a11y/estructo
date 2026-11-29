## 29/11/2026 — PS.6b: água da piscina elevada como carga Variável

- Decisão do Eng. Rodrigo (29/11/2026, 09h25 Cuiabá, D-834): a água da piscina elevada vai ao edifício como carga
  Variável; o peso próprio do fundo e das paredes continua Permanente.
- `piscinas/cargas_edificio.parcelas`: cada nó de apoio vira uma carga concentrada com a reação do PP na parcela
  permanente e a da água na variável.
- `cargas/somatorios._piscinas`: uma parcela «piscina» por natureza.
- Teste `test_piscina_elevada_edificio.py`: contas à mão separadas por caso (Permanente 157,00 kN, Variável 96,14 kN),
  no somatório e no balanço da grelha.

Pendências: nenhuma desta mudança.
