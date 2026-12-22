## 21/12/2026 — VI.11c2o: negativo do apoio também no ponto a L/12 (D-2423)

- Item: fila da frente A (obra-padrão × TQS), geometria, aço necessário fora da meta: Piso 1, V1 vão 2 «As apoio esq.»
  2,34 × 1,76 cm² (24,5 %), V2 vão 2 «As apoio dir.» 2,12 × 1,76 (16,7 %), V1 vão 3 2,19 × 1,97 (9,6 %).
- Causa: nesses vãos o RELGER marca «Diagrama M[-] nao usual» e arma o negativo pelo ponto a L/12 (2º dos 13 pontos da
  VGESFS), maior que o do eixo efetivo; o Estructo lia só o eixo efetivo (D-2313) e caía na mínima.
- O que mudou: critério `vigas_negativo_ponto_l12` (sim), `dimensionamento.negativos_por_lado(…, ponto_l12)`.
- Placar (geometria): aço na meta 256 → 258/260, apertada 249 → 252. Obra-padrão: igual (1596/1596, aço 536/536).
- Também: os nós «só no TQS» junto do P2 (5,952; −0,027) e (6,257; −0,010) e do P11 (12,047; 12,047) da geometria são
  pontas de barras rígidas até a mola do apoio (o TQS desloca o apoio; o Estructo apoia o nó de dentro): reações iguais
  a 0,4 % (1,321 × 1,323; 4,348 × 4,364 tf), sem efeito no placar. Saem da fila.
- Pendências: V330 da obra de treliçadas (só a mínima); janela da D-2336 com este ponto nas vigas de transição.
