## 27/12/2026 — VI.11j17: V208 e V209 no P7 da Cobertura da OBRA-6

- **Causa (D-4454):** as duas vigas são alinhadas e acabam a 5 mm uma da outra. O TQS as liga entre si, com uma só ligação no pilar; o Estructo só fazia isso
  até 1 mm. Agora vale até 1 cm, no Modelo VI.
- **Resultado:** some a força que sobrava no P7. OBRA-6 com 300 de 348 reações na meta (eram 296) e 1.337 esforços (eram 1.334); aço igual.
- **Não fechou:** a reação da V209 no P7 (−4,1 × −2,7 kN do TQS) e o N do lance do P7 acima da Cobertura (7,5 × 15,8 kN, antes 14,9).
- **Testes:** `tests/test_portico_p1_vigas_alinhadas_d1970.py`, com folga de 5 mm, 35 mm e desvio lateral.

**Reprocessar:** OBRA-6. Só cálculo.
