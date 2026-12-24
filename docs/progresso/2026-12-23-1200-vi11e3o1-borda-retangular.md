## 23/12/2026 — VI.11e3o1: nervura junto da viga como a faixa maciça do TQS (D-2640)

- Bidirecional: a nervura encostada na viga é dimensionada como o retângulo que vai da viga à primeira cubeta. Mínima de 1,674 cm² nas 24 faixas
  de borda do EST-OP-LAJES (antes 0,82 a 0,85), igual ao FAP; também iguais as de 21,5 e 16,75 cm do EST-OP-GEOMETRIA-2.
- Barras distribuídas na faixa (4 ø 8 a cada 9,5 cm no modelo), no lugar das duas da nervura. As outras nervuras não mudam.
- Furo perto da viga: a faixa da viga não perde mais o comprimento nem o momento quando o furo tira a cubeta ao lado.
- Flecha: a linha da grelha junto da viga conta só o aço que existe na faixa.

Testes: `test_laje_nervurada_borda_retangular_d2640.py`; no `test_laje_nervurada_bi_furo_aco_d2616.py` a conferência de esforço perdido inclui a
faixa da viga. Os oráculos da seção T na borda seguem com o critério desligado.

Revisão independente: achou o esforço perdido no furo junto da viga, barras sobrepostas no furo que estreita a faixa e a face errada da viga
excêntrica; os três corrigidos, com teste.

Pendências: fim da D-2640.
