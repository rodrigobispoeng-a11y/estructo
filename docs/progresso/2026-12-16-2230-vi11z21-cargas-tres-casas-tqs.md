## 16/12/2026 — VI.11z21: cargas da grelha com 3 casas em tf/m como o .GRE do TQS; caso 1 × soma dos casos (D-2353)

- **Item:** VI.11 obra-padrão × TQS, fila do placar 52: momentos de pilar no eixo menor, Tipo V10 R na V5 e
  Transição V5 vão 1.
- **Decomposição:** o caso 1 do FOR0001.RSX (o da CARPIL) não é a soma dos casos 2 a 4: as cargas de cada caso vão ao
  .GRE com 3 casas em tf/m. No eixo menor dos pilares a diferença do próprio TQS tira 19 de 118 lances da meta; o
  Estructo fica entre o caso 1 e a soma (11 fora contra o caso 1, 10 deles dentro da folga |caso 1 − soma|). Na V10,
  a grelha do TQS com as cargas exatas do Estructo já dá a R na V5 +0,10 kN (2,02 → 2,12): é o arredondamento.
- **O que mudou:** critério `grelha_cargas_tres_casas_tqs` (desligado) em `analitico/cargas.py`
  (`cargas_em_tres_casas_tf`). Placar 53 com ele ligado: reações 268/268 e vigas sem fora, pilares 29 → 87 fora; fica
  desligado. Roteiros: `tools/bench/momentos_pilares_c1_soma.py` (caso 1 × soma × Estructo) e
  `momentos_pilares_rsx.py --portico enrijecido` (casos 1 a 4 e a soma).
- **Teste:** `tests/test_grelha_cargas_tres_casas_d2353.py`.
- **Pendências:** decisão do Eng. Rodrigo sobre a folga |caso 1 − soma| nos momentos de pilar (cartão de 16/12).
