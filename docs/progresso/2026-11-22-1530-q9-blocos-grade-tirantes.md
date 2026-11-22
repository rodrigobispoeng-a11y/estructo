## 22/11/2026 — Q.9: blocos em grade (2 × 3, 3 × 3, 3 × 4) com tirantes sobre as linhas de estacas

Pedido do Eng. Rodrigo (thread «Fluxo completo blocos», 22/11 10h42 de Cuiabá): «pode seguir» com a fatia dos blocos
em grade com tirantes diagonais.

O que mudou:
- `bielas._arestas_grade`: em grade completa de mais de 4 estacas, tirantes só entre vizinhas em x e em y (D-480);
  `bielas._diagonais_grade`: escoras horizontais de concreto nos painéis (só compressão), para a grade não ser
  mecanismo com cortante e momento.
- `central`: a escora entre estacas não entra na verificação de tg θ das bielas.
- Com isso o 2 × 3, o 3 × 3 e o 3 × 4 do catálogo passam a sair com o detalhe do B10 (faixas x e y, gaiolas, pele).
- Teste novo `tests/test_blocos_grade_tirantes.py` (topologia contada à mão, simetria, equilíbrio com V, M e T, 2 × 2
  inalterado, fora de grade inalterado). Testes de blocos: 440 passaram.
- Capturas `docs/capturas/q9-grade-*.png`.

Pendências: D-480 (perguntas a e b).
