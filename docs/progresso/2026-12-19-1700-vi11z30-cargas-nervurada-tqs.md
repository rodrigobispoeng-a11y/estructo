## 19/12/2026 — VI.11z30: cargas por área da nervurada fixas por seção, como o TQS (D-2358)

- **Item:** obra-padrão × TQS, fila da frente A, item 2 (barras do Piso 2 com carga ≠ .GRE).
- **O que mudou:** critério `grelha_cargas_nervurada_tqs` (padrão sim) e `_cargas_da_nervurada_tqs` (nervura p·e/2,
  faixa com o resto de 1,01·p·A); no PP da nervurada (D-2355) a nervura pelo intereixo e o total sem descontar os
  cantos dos pilares com a D-2357 ligada (`_nervuras_e_outras`). Roteiro `tools/bench/cargas_gre_planta.py`.
- **Testes:** `tests/test_cargas_nervurada_tqs_d2358.py` (oráculo à mão); `test_pp_nervurada_tqs_d2355` confere a
  nervura pelo intereixo (o valor à mão 0,78125 do docstring não muda; antes a asserção usava a largura da seção, que
  na nervura junto da faixa é maior); `_ANTES_DA_D2240` volta o critério novo a «não».
- **Medido:** Piso 2, cargas de barra de laje ≠ .GRE (3 casas) 264 → 24; Tipo, Transição e Cobertura 0.
- **Pendências:** as 8 barras da treliçada junto do P1 e do P7 (linha x = 4,8625, item 3 da fila).
