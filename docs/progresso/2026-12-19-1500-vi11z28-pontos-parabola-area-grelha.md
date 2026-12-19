## 19/12/2026 — VI.11z28: 13 pontos pela parábola (D-2356) e carga da laje na área sem os pilares (D-2357)

- **Item:** obra-padrão × TQS, os dois esforços de viga que faltavam (Piso 2 V1 vão 1; Transição V5 vão 1).
- **O que mudou:** `DiagramaViga.momento` (cúbica de Hermite com V = dM/dx) e o comparador das vigas lendo os 13 pontos
  e as pontas da janela por ela (D-2356); critério `grelha_carga_laje_area_sem_pilares` (padrão sim) e
  `Somatorio.areas_grelha` (D-2357). Roteiro novo `tools/bench/momentos_vigas_rsx.py` (momentos de uma viga no pórtico,
  caso a caso, Estructo × FOR*.RSX); `placar_vigas_pickle.py --tres-casas` (folga da D-2354 no placar pelo pickle);
  `momentos_pilares_rsx.portico` guarda o mapa das vigas.
- **Testes:** `tests/test_momento_exato_d2356.py`, `tests/test_grelha_area_sem_pilares_d2357.py`; grupos de grelha,
  cargas, critérios e comparador (1108 testes) passando.
- **Medido (pickle das vigas com `grelha_pp_nervurada_tqs`):** vigas esforços 588/588, reações 268/268.
- **Pendências:** rodada completa da obra-padrão (placar 58); P7 (linha x = 4,8625 da treliçada); nervurada e treliçada
  do Piso 2 ainda com 99 barras de carga diferentes no .GRE.
