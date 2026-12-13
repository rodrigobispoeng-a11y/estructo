## 13/12/2026 — CAL.15 calibração do detalhamento: bitola dos grampos de ancoragem pela quantidade (D-2113)

- Item: fila da CAL.14, «bitola dos grampos de ancoragem pela quantidade (TQS ø6,3/8/10)».
- Regra do TQS (K4 = 1, caso 3, docs.tqs.com.br id 1903876504): 2ª bitola com 1–2 grampos, 3ª com até 4, 4ª acima;
  conferida em todos os «GRAMPOS» dos FLEXPS.LST da OBRA-2 e da OBRA-3 R02.
- Mudou: `armacao.bitola_grampo_ancoragem`, critério `vigas_ancoragem_grampo_pela_quantidade` (padrão NÃO: o Eng. Rodrigo manteve ø10 sempre, 13/12 00h08 UTC), usado pelos
  grampos do positivo (D-409/D-2003) e do negativo (D-414). Suspensão segue ø10 (D-2002).
- Teste: `tests/test_grampo_ancoragem_bitola_cal15_d2113.py` (oráculo à mão com as áreas das barras).
- Medido: OBRA-2 4 780,8 → 4 772,4 kg (TQS 5 126,5), 4 vigas com grampos iguais ao TQS (antes 0); OBRA-3 R02 2 287,2 →
  2 282,4 kg (TQS 2 331,6), V101 2 ø8 (TQS 3 ø8).
- Medição acima com o critério ligado; com o padrão o desenho não muda.
- Pendências: V313/V316 da OBRA-3 R02 dão erro ao rearmar do pickle já na
  main (não é desta fatia).
