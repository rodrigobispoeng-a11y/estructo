## 24/12/2026 — VI.11e3t3: nervuradas com furo encostado na viga, como o TQS

- Grelha das nervuradas uni e bidirecionais com o furo na viga ou a 20 cm dela igual ao .GRE do TQS, fora as diferenças da D-2733.
- Aço positivo a até 2 % do FAP em 94 de 95 barras do Piso 2 e em todas as do Piso 1 com momento.
- Mesa da viga até o furo da laje, no vão inteiro (D-2734): 34 de 34 vãos iguais ao .GRE e ao RELGER. Vale para todas as obras.
- Negativos cortados no furo, com reforço. Chamadas não centradas que ficavam sobre outro texto ganham linha de chamada.
- `tools/bench/faixas_positivas_fap_tqs.py`: Estructo × FAP, barra a barra.

O teste da D-2556 tratava o furo na primeira fileira da unidirecional como recusado, por falta de caso; o TQS agora tem o caso (L4 do Piso 2) e o
furo passou a ser calculado. Nenhum valor de oráculo mudou.

Pendência: treliçada (Piso 3) e conferência da maciça (Cobertura) com o TQS (VI.11e3t).
Testes: `test_laje_nervurada_furo_na_viga_d2733.py`, `test_mesa_viga_furo_da_laje_d2734.py`.
