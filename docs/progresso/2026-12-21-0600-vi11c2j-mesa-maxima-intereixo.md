## 21/12/2026 — VI.11c2j: nervura com mesa maior que o intereixo também com a T do intereixo (D-2418)

- Item: fila da frente A (obra-padrão × TQS), geometria Piso 1: V1 R P3 (rigidez).
- O que mudou: critério `grelha_nervura_mesa_maxima_intereixo` (padrão sim): a barra no eixo de uma nervura com largura
  tributária maior que o intereixo fica com a T do intereixo, como as seções 7 e 24 dos .GRE. Roteiro novo
  `tools/bench/rigidez_grelha_tqs.py` (I e J de cada barra do .GRE × a barra do Estructo na mesma posição).
- Placar (geometria): V1 R P3 9,6 → 6,2 %, esforços na apertada 675 → 679/744, reações na apertada 103 → 104.
- Pendências: elo rígido da grelha como a barra RIGID do TQS (10·E, 1 × 1 m) junto do P2 girado; resto das faixas e
  células; P7 eixo menor; P8 lance 1.
