## 12/12/2026 — VI.10pt2: nervura de travamento solta no pilar do canto reentrante, como o TQS (D-2101)

- `analitico/grelha.py`: `travamento_solto_no_pilar` na `ponta` da linha; a nervura de travamento da treliçada que chega
  à face do pilar sem viga cortando dentro dele e que, do outro lado, correria na faixa de uma viga paralela do lado
  menor do eixo acaba solta (antes, G11 na face). `_na_faixa_paralela` ganhou o lado (`maior`). Critério novo
  `grelha_travamento_solto_no_pilar` (Análise › Lajes › Pilares, padrão 1).
- Teste com oráculo à mão: `tests/test_travamento_solto_no_pilar_d2101.py`.
- Medida: OBRA-9 L206, vigota sob a parede Md 5,1 → 10,9 kN·m (TQS 9,9); 19 vigotas mudam na OBRA-9 (R01/R02), As
  abaixo de 90 % do TQS 8 → 0; as outras 7 obras com treliçada não mudam (os 6 travamentos que chegam a pilar nelas já
  tinham o apoio do TQS).
- Pendência: P19 da OBRA-3 (o TQS atravessa o pilar também no sentido decrescente, fila da D-1976); L207 da OBRA-9 R02
  acima do TQS (Md 7,4 × 2,9).
