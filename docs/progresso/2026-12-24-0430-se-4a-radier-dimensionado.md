## 24/12/2026 — SE.4a: radier dimensionado

- Edifício apoiado só no radier passa a resolver nos Modelos IV e VI: molas horizontais do solo (D-2811) e base dos pilares presa no plano (D-2812).
- Soma das áreas das molas igual à da laje (D-2810). Saem as barras repetidas no contorno da laje apoiada só no solo.
- `estructo/fundacoes/radier.py`: tensão no solo contra a admissível, recalque, distorção entre pilares, flexão nas duas faces, cortante, punção
  pelo CalcPunc e armadura em malha com reforços. O cálculo ainda não aparece na tela.
- Estaca: uma leitura do NSPT por metro contado da cabeça, como o TQS (D-2796). Maior diferença de CRV nas 18 estacas: de 37 % para 6,8 %.
- O processamento das lajes avisa que a armadura de cima dos vãos do radier não está nele.
- Testes: `tests/test_radier_se4.py` (equilíbrio; viga infinita sobre base elástica, Hetényi, 1946; armadura e tensões à mão).
- Pendências: comparação com o TQS (D-2811, D-2815) e a SE.4b, tela e prancha.
