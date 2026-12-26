## 11/12/2026 — D-2071 malha do bloco abaixo de 10 cm quando não cabe (OBRA-7, B2)

- B2 da OBRA-7 recusado com «malha de 207,9 cm² não cabe em 382 cm» (s_min fixo de 10 cm, ø25 no máximo). O TQS
  calcula 253,7 cm² (BLOCO.LST) e arma ø25 c/7,5.
- `armacao._malha`: sem nada que caiba até 10 cm, desce o espaçamento até `espacamento_limite` (φ + max(2,5 cm, φ),
  18.3.2.2 com a folga do escritório). B2: ø25 c/9.
- Testes: `test_blocos_espacamento_abaixo_s_min_d2071.py` (4, à mão).
