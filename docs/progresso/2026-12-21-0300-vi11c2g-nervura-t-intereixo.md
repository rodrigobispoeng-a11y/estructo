## 21/12/2026 — VI.11c2g: nervura com largura tributária menor que o intereixo segue com a T inteira (D-2415)

- Item: fila da frente A (obra-padrão × TQS), geometria Piso 1: reação da V2 no P11 (11 %) e da V1 no P3 (6 %).
- O que mudou: critério `grelha_nervura_mesa_minima_intereixo` (padrão 1): a barra no eixo de uma nervura com largura
  tributária menor que o intereixo leva a T do intereixo inteira (seção 7 do .GRE do TQS); a linha fora do eixo, a que
  corre dentro de viga paralela e a mesa mais larga da D-2358 ficam. `diag_grelha_regiao.py --caso todos` soma os casos
  para comparar com o NC1 do TQS.
- Placar: geometria reações 118 → 123/124, esforços 712 → 713/744, aço 255 → 256/260 (V2 R P11 11 → 4,2 %; V1 R P3 e
  R P2 dentro de 5 %); obra-padrão 1596/1596 (apertada 1593), reações 268/268, aço 536/536.
- Pendências: P8 lance 1 da geometria (0,4 kN·m), P5/P6/P7 do lance 1 na laje lisa, P8 lances 4/6/7, Tipo V5 R P16.
