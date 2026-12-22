## 21/12/2026 — VI.11c2m: resto das cargas da nervurada pela largura de carga das faixas e células (D-2421)

- Item: fila da frente A (obra-padrão × TQS), geometria Piso 1: cargas das células sem fôrma em volta do capitel
  (P7 lance 1 eixo menor e P6 lance 1 eixo maior).
- Causa: o resto das cargas da nervurada ia uniforme às faixas e células; no .GRE vai proporcional à largura de carga
  (o b da seção; na célula cortada pelas duas barras, b − b²/(2·L)).
- O que mudou: critério `grelha_resto_nervurada_pela_largura_tqs` (padrão sim) em `estructo/analitico/cargas.py`
  (`_larguras_do_resto`, usada no PP e nos demais casos da nervurada). Oráculos antigos do resto uniforme presos pela
  fixture `resto_uniforme_antes_d2421`.
- Placar (geometria): barras com carga ≠ .GRE 392 → 128; reações na apertada 108 → 118/124; esforços na meta
  725 → 727/744, na apertada 698 → 712; P7 l1 eixo menor 1,92 → 2,12 (TQS 2,84); P6 l1 eixo maior 3,30 → 3,21 (3,04).
  Obra-padrão: cargas da grelha idênticas.
- Pendências: barras do capitel dentro do P7 girado (laje no .GRE, elo no Estructo); célula junto do P2/P11 girados;
  faixa 2 % acima.
