## 24/12/2026 — SE.4c: punção do radier perto do bordo como o TQS

- **O que mudou:** o contorno da punção do radier passa em volta das quatro faces do pilar e abre perto do bordo, a meia dimensão do pilar dele. O
  momento vai ao centro do contorno aberto. Antes a borda livre passava pela face do pilar, mesmo com ele recuado 80 cm.
- **Resultado:** 0,45 MPa no canto e 0,43 na borda, contra 0,45 e 0,42 no TQS (antes 0,71 e 0,85). Menos conectores: 8 a 11 por
  contorno em vez de 12 a 30.
- **Como foi medido:** desenho da punção do EST-RADIER e de um segundo radier, o EST-RADIER-3, com pilares retangulares, um faceado e um a 20 cm
  do bordo. Doze pilares, tabela na D-2815.
- **Critério novo:** `puncao_radier_contorno_aberto`, ligado.
- **Pendências:** SE.4b (tela e prancha), SE.5 (radier estaqueado). Pilar circular perto do bordo sem verificação. Conferir se a laje lisa sobre
  pilares do TQS segue a mesma regra.
