## 12/12/2026 — CAL.13 calibração do detalhamento: força a ancorar no apoio extremo (D-2110, D-2111)

- Item: fila da CAL.12, «igualar a força a ancorar ao Asn do TQS» (grampos de ancoragem que só o Estructo põe).
- Achado: o RELGER.LST do TQS lista por apoio o «Asapo[+]» = Vd DAQUELE apoio/fyd (V39 da OBRA-2: 0,85 e 0,83 cm² =
  reações × 1,4/fyd). O Estructo ancorava nas duas pontas a maior cortante do vão. Em 99 apoios da OBRA-2 a mediana
  Asapo/Estructo passa a 1,02. O TQS ainda difere onde o apoio tem momento negativo (ancora só As,vão/4) e onde o Vd é
  pequeno (mínimo As,vão/3): o Estructo segue a 18.3.2.4.1 nesses casos.
- Mudou: critério `vigas_ancoragem_cortante_do_apoio` (padrão sim, D-2110), `armacao.cortante_no_apoio`; critério
  `vigas_ancoragem_minimo_como_tqs` (padrão NÃO, D-2111 em cartão): mínimo do trecho reto reduzido pelo gancho como o TQS.
- Teste: `tests/test_ancoragem_cortante_do_apoio_cal13_d2110.py` (oráculo à mão: biapoiada com carga concentrada,
  33 e 56 kN nas pontas; mínimo da 9.4.2.5 × 0,7·ℓb,mín). Testes de vigas, ancoragem, grampos e critérios passando.
- Medido (vigas, redimensionando do pickle): OBRA-2 4 756,1 → 4 746,3 kg (com a D-2111: 4 740,4; TQS 5 094,4); vigas
  com grampo que o TQS não tem: 12 → 7 (3 com a D-2111). OBRA-3 R02 2 649,9 → 2 645,7 kg (2 641,4; TQS 2 680,7); saem os
  grampos da V114 e V318, a V902 fica com 1 no P6 (eram 5 + 1).
- Pendências: D-2111 (cartão ao Eng. Rodrigo); V17 da OBRA-2 perde o grampo que o TQS põe (lá o mínimo As,vão/3 do TQS
  governa); V116 da OBRA-2 (TQS 10 + 4 ø10) segue na fila.
