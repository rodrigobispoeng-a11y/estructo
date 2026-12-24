## 24/12/2026 — VI.10e5 Armadura automática em laje de contorno recortado

- A laje maciça de contorno recortado agora sai armada (D-2914): barras de contorno a contorno em cada tira, «C=VAR» no lado inclinado, negativo em cada apoio e U na borda livre.
  Antes a planta mostrava «NÃO DETALHADA».
- Junta sem viga da rampa com o patamar armada como continuidade (D-2915).
- OBRA-7: L8001 e L102, e também L1001, L1003, L1004, L1006, L205, L206, L8004 e a L1 do tipo. L8001 em y: 26 ø 6,3 c/12 contra 26 ø 6,3 c/12,5 da referência; L8003 em x: 39
  contra 38 barras.
- O revisor achou o canto reentrante sem armadura negativa: agora toda a envoltória negativa da grelha é conferida, e o que os lados não cobrem ganha o «negativo interno»
  (L102, L103, L8001, L8004 e a L1 do tipo na OBRA-7).
- Memória, resumo, incêndio, 3D e conferência de choques usam a tira e o contorno da laje.
- Nome da laje: ao fugir dos textos, não sai mais do contorno.
- Testes: `tests/test_laje_macica_recortada_d2914.py` (oráculos à mão). `tools/bench/conferir_lajes_recortadas.py` lista as recortadas e os apoios sem negativo.
- Pendências: nervurada recortada (L201, L202 e L601), furo e pilar interno, continuidade sobre viga inclinada, lajes sem barra na grelha (L101 e a L2 do tipo).
