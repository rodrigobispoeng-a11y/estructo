## 11/12/2026 — VI.10b4b: P3 da OBRA-3 no pé-direito duplo, VTN × enrijecido × hiperestático (D-1840)

- Leitura do TQS (OBRA-3 R02, PARTEPL.LST e FOR0001.RSX): o TQS-Pilar usa a envoltória do pórtico principal e do VTN,
  cada um com o hiperestático de protensão × 0,86/0,64 (γp 1,2/0,9); os esforços do lance batem exatamente com a soma
  dos casos do RSX. O «~0,65 do VTN» era o hiperestático (sinal contrário no topo do P3) somado a um pacote antigo
  (R00 com o TQS-Pilar de um pórtico anterior). Nada muda na envoltória D-996/D-1054.
- `tests/test_pilares_vtn_hiperestatico.py`: as combinações do VTN levam o hiperestático com γp 1,2 e 0,9
  (superposição à mão).
- OBRA-3 R02 com #1305/#1308/#1314: P3 64,6 × 75,3 kg do TQS (lance duplo 8 ø10 × 10 ø10; momentos ~7 % abaixo).
- Pendências: hiperestático no topo do P3 21 % abaixo do TQS e VTN G+Q 12 % abaixo (frentes C8/C3); pilares da R02
  com aço bem abaixo do TQS (P9, P13, P20, P21, P8) e P16 acima, para a frente C5 seguinte.
