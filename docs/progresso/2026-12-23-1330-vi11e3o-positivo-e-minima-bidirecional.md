## 23/12/2026 — VI.11e3o: positivo por faixa de nervuras e mínima do negativo da bidirecional como o TQS (D-2690, D-2691)

- Positivo: as faixas junto das vigas saem da média das nervuras. Nas L1 a L6 do EST-OP-LAJES o aço necessário passa de +28 a +39 % para +0,64 %
  (x) e −0,13 % (y) do FAP. A regra confere em 26 faixas de três modelos (`tools/bench/faixas_nervuras_tqs.py`).
- Laje lisa: de +18 a +86 % para +0,8 a +11 % no momento.
- Negativo: mínima pelo Md,mín com a capa tracionada, 1,476 e 1,540 cm² por nervura, igual ao FAN. Antes, 0,71 na borda e 1,06 na continuidade.
- Os dois critérios nascem ligados. Oráculos escritos com o agrupamento antigo usam a fixture `nervuras_sem_faixas_antes_d2690`.

Testes: `test_laje_nervurada_faixas_d2690.py`, com os valores do FAP e do FAN.

Pendências: fim da D-2690 e da D-2691 (VI.11e3r).
