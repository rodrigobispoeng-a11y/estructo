## 23/12/2026 — MF.1 a MF.4: calculadora de elementos finitos 2D e 3D, análise linear

- **O que é:** janela isolada (aba Calculadora, «Elementos finitos»), que não depende do modelador nem do processamento.
- **Motor (`estructo/mef/`):** barras de Timoshenko, membrana com modos incompatíveis, casca fina (DKQ) e espessa (DKMQ),
  apoios e molas em ponto, linha e área, malha automática de quadriláteros conforme entre áreas, combinações por superposição.
- **Janela (`estructo_ui/mef/`):** desenho com captura, vinculações, cargas, malha, combinações e resultados (campo de tensões,
  principais, deformada, N, V e M, reações, tabelas, CSV, memorial em PDF). Cálculo só no botão Calcular (F5).
- **Oráculos:** remendo de MacNeal e Harder, placas e viga-parede de Timoshenko, casca de Scordelis-Lo, furo de Kirsch e
  Howland, tubo de Lamé, viga em base elástica e soluções de barra à mão (`tests/test_mef_analise.py`).
- **Tempos (`tools/bench/medir_mef.py`, contêiner sem placa de vídeo):** Calcular 1 s com 4 mil
  elementos e 4,7 s com 24 mil; troca de combinação 20 ms de conta com 24 mil; captura e giro abaixo de 3 ms de conta.
- **Revisão independente:** achou 12 defeitos nas bordas do motor, todos corrigidos com teste: variável favorável fora da combinação
  (o oráculo do teste da envoltória, que só somava, passou a ser o da NBR 8681:2003, 5.1.3.1), face +3 sempre a de cima na área
  inclinada, carga linear sobre barra como carga da barra (exata, também trapezoidal), carga ou apoio fora da estrutura recusado,
  propriedade renomeada sem trocar de dono, resultado velho fora das leituras, das combinações e do CSV.
- **Dúvidas:** D-2650 (momento da barra no plano da parede) e D-2651 (cortante de borda da placa espessa).
- **Pendências:** ok visual; MF.5 em diante. A comparação com o SAP2000 ainda não foi feita.
