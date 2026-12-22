## 21/12/2026 — VI.11c2t: faixas de laje do pilar solto com o desempate do TQS (D-2428)

- Item: fila da frente A, geometria, P7 lances 1 e 2 fora da meta no eixo de menor momento (pórtico VTN 2,08 × 2,81 e
  2,58 × 3,06 kN·m).
- Causa (ESPACIAL/FOR0001.POR do TQS V25): no Piso 1 (laje lisa) o P7 fica preso no plano por barras de diafragma ao
  P8 e ao P11; o Estructo o ligava ao P3 e ao P6. Todos a 6,00 m de eixo: o empate era desfeito por y e x. As cargas do
  Piso 1 no P7 batiam (0,1–2 %); mudava a partilha do momento entre os lances.
- O que mudou: critério `portico_faixa_desempate_tqs` (1, como o TQS): no empate de distância, o preso por viga antes do
  solto já preso por faixa, depois a menor distância entre as faces (`_distancia_faces` em `analitico/portico.py`). O
  teste da D-2210 com empate ficou preso com o critério em 0 (oráculo sem mudança).
- Descartado: «preso na rodada só serve na seguinte» (mudava 45 das 240 faixas da OBRA-4).
- Placar: geometria (placar19 contra o placar17) esforços na meta 731 → 738/744, apertada 720 → 725, total fora 43 → 40;
  OBRA-4: 239/240 faixas iguais ao .POR, como antes; obra-padrão (placar82): igual ao placar80 (3031 dentro, 105 fora).
- Pendências: P6 lances 2 a 4 e P5 lance 1 (cancelamento: vigas a 0,5 % do TQS), P8 lances 1 e 2 (0,07 kN·m).
