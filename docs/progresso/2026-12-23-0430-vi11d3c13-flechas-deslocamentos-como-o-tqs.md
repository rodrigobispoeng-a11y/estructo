## 23/12/2026 — VI.11d3c13: deslocamentos de serviço e flechas com o módulo do TQS (D-2603)

- **Deslocamentos do vento (0,3·vento):** topo 5,98 → 5,54 cm (TQS 5,54) e 2,11 → 1,95 cm (TQS 1,95) no EST-OP-CARGAS-16B; entre pisos
  0,411 e 0,150 cm (TQS 0,41 e 0,15). O pórtico de serviço passa a usar 1,1·Ecs (`els_fator_modulo`), o que fecha a D-371.
- **Flechas da grelha:** critério novo `servico_modulo_tf_tqs`, ligado: E, fct e Es com 1 tf = 10 kN, como o GRELHANL.DAT. A flecha cresce
  1,97 % na peça íntegra e mais na fissurada. Vale para vigas, lajes e a curva carga × flecha.
- **Testes:** `tests/test_servico_modulo_tqs_d2603.py` (leituras do TQS, balanço e laje fissurada à mão). Os oráculos escritos com o Ecs
  rodam com os padrões de antes, sem mudar o oráculo.
- **Roteiro:** `tools/bench/deslocamentos_servico_cargas.py` (sem o notebook).
- **Pendência:** comparar a flecha da grelha não linear com uma rodada no TQS; o modelo não tem essa grelha processada.
