## 30/11/2026 — S.5d2 linha da malha junto da face da viga

- Achado da rodada S.5d (Piso 3 do edifício de teste do CT-D4 no TQS V26): o TQS leva 5,5 vezes mais carga das lajes
  direto aos nós de pilar. Causa: a linha da malha a 2,5 cm da face da viga existe no TQS e chega ao pilar com apoio
  próprio; no Estructo ela saía pela distância mínima ao contorno (5 cm, hipótese da D-192 para a face de viga).
- Mudança: critério novo `grelha_distancia_face_viga` (padrão 0, como o TQS). A face exatamente paralela de viga não
  tira mais a linha; a face quase paralela (até 1°, T.1b3) continua tirando, para não criar barras de milímetros.
  O teste antigo da hipótese (`test_grelha_discretizacao_k3d6b`) liga o critério, sem mudar o oráculo.
- Teste novo: `tests/test_grelha_face_viga_s5d2.py` (oráculo à mão: linha a 3 cm da face e 13 cm do eixo fica).
- Efeito no Piso 3 (razões; números em privado/tqs-rodadas-30-11/S5d-CT-D4-P3): malha das maciças igual à do TQS;
  carga direto nos nós de pilar de 0,18 para 0,56; V5 de 1,11 para 1,04 e V6 de 1,24 para 1,11 (G); flecha da L1
  de 1,07 para 1,01.
- Pendências: linha de borda da nervurada (a do Estructo 1,43 vez mais longe da viga); S.5d3 (treliçada).
