## 10/12/2026 — CAL.1 viga de desnível: laje além da ponta da viga (D-1734)

- `vigas/desnivel_laje.py`: a estação de laje além da ponta da viga não entra no m_d nem na faixa da laje (a projeção
  presa na ponta punha a laje do vão vizinho «junto da viga» dos dois lados). OBRA-2: V129 ø12,5 c/7 → ø5 c/19 (TQS
  ø5 c/18); vigas com armadura do TQS 4 040 → 4 007 kg com o #1284.
- Teste: `tests/test_desnivel_pontas_d1734.py` (geometria à mão).
- Pendente: ok visual do Eng. Rodrigo.
