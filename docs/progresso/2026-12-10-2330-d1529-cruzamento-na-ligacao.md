## 10/12/2026 — D-1529: cruzamento de vigas em cima da ligação de eixo fora não vira nó

- `analitico/portico.py`: `_Gerador.encontro_na_ligacao_fora`. O encontro (e o vértice do cruzamento) que cai na faixa
  da viga de eixo fora sobre um pilar, com a outra viga também chegando a ele, sai. As duas ligam no nó do pilar, como o
  nó 291 do FOR0001.POR do TQS na OBRA-9 (V205 × V211 no P12).
- OBRA-9: P12 RX 1,64 → 1,70 mrad (TQS 1,78), RY −1,12 → −0,76 (TQS +0,60, sinal ainda trocado). Vai com o #1272 para a
  medição em Modelo VI.
- Teste `tests/test_portico_cruzamento_na_ligacao_d1529.py` (falha sem a regra).
