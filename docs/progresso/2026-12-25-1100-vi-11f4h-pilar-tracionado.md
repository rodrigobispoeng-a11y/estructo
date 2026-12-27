## 25/12/2026 — VI.11f4h (1ª parte): pilar tracionado com o aço do TQS (D-3131)

- Rodada no TQS V26 com 15 pilares iguais, um esforço de cada vez: na combinação de tração o TQS arma com 2 vezes o aço do equilíbrio da seção, e o
  tirante sem momento leva um momento mínimo.
- O Estructo passa a fazer igual, com o critério `pilares_fator_as_tracao` (padrão 2). Os 14 lances tracionados da rodada ficam a menos de 5 % do TQS.
- OBRA-10 limpa: P25, lance 4, de 2,30 para 4,61 cm² (TQS 4,70). OBRA-12 e OBRA-13 sem mudança nos pilares.
- Reprocessar os edifícios com pilar tracionado. Desligar: critério em 1.
- Testes dos pilares, das grelhas e dos critérios: 2.799 passaram; seis dos cartões de critérios falham no contêiner também antes desta mudança.
- Pendência: na seção só com tração e sem momento, com o critério em 1, o aproveitamento mostrado é 0 (falta comparar com o N resistente).
