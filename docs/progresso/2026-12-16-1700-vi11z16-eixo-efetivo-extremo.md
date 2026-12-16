## 16/12/2026 — VI.11z16: o comparador de vigas lê o vão do apoio extremo até o eixo efetivo

- Item: validação da obra-padrão (VI.11), esforços das vigas fora da meta.
- Achado: a V1 vão 4 (e vão 1) das quatro plantas tinha Mk mín no ponto 11/12 até 27 % maior que o do TQS, com o valor
  no apoio igual. Não era esforço: com o trecho rígido da viga no pilar (D-1078) o diagrama do apoio extremo termina na
  ponta do elo (face − 0,3·h) e não tem estação do outro lado, então o comparador caía no eixo do pilar e espalhava os
  13 pontos num vão maior (V1 vão 4 do Piso 2: 4,90 m × 4,75 m da VGESFS; vão 1: 4,775 × 4,725).
- Mudou: `comparar_vigas._trecho_eixo` usa no apoio extremo a ponta do trecho rígido (o eixo efetivo, NBR 6118:2023
  14.6.2.4). Cálculo e desenho não mudam. Roteiro `tools/bench/placar_vigas_pickle.py` (placar das vigas pelo pickle
  do `diag_vigas_obra.py`, em segundos).
- Efeito (pickle da main de 16/12): esforços das vigas dentro da meta 557 → 569/588 (> 10 %: 13 → 6); reações 268/268
  e aço 378/378 iguais. V1 vão 4 do Piso 2: Mk mín no ponto 11 −25,09 → −20,73 (TQS −20,82).
- Testes: `tests/test_comparar_vigas_eixo_efetivo_extremo_vi11z16.py` (oráculo à mão pela 14.6.2.4) e
  `test_comparar_vigas_trecho_rigido_k3d5k2.py`.
- Pendências: esforços das vigas que faltam (Transição V4 vão 2, Piso 2 V8 vão 1, V5) e os momentos pequenos dos
  pilares no eixo de menor momento.
