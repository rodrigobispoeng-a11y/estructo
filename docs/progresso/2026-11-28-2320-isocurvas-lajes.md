## 28/11/2026 — Isocurvas do resultado nas lajes da grelha (TQS × Estructo, captura 04)

- `estructo/analitico/visualizador_esforcos.campo_das_lajes` (sem Qt): o campo do resultado nos nós das lajes (média
  das pontas das barras) e os triângulos de Delaunay só dentro da malha (o canto oposto da diagonal tem de existir:
  reentrância e abertura ficam de fora). Hipóteses na D-728.
- Visualizador de esforços: botão «Isocurvas» (ícone novo `isocurvas_lajes.svg`) no grupo «Deslocamentos», como no
  TQS. As curvas nas divisas da legenda, na cor da faixa; se a legenda é das vigas, o intervalo das lajes em 14 faixas.
- Testes: `tests/test_isocurvas_lajes.py` (malha em L à mão: 8 nós, 6 triângulos, isocurva v = 5 na reta x = 0,5;
  média no nó; grelha do edifício-exemplo com as curvas dentro da malha).
- Captura: `docs/capturas/isocurvas-lajes.png`.
