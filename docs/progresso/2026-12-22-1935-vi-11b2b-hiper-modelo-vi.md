## 22/12/2026 — VI.11b2b: hiperestático no modelo VI e linha da malha na face do pilar

- Pórtico do modelo VI: o hiperestático das RPUs entra nas barras das lajes e das vigas (`modelo_vi.
  _com_hiperestatico_das_rpus`, D-2533); antes o caso HIP ficava sem carga nesse modelo.
- Grelha: a linha da laje exatamente sobre a face do pilar, com laje do lado de fora, atravessa o pilar como no TQS
  (critério `grelha_linha_na_face_atravessa_pilar`, padrão 1, D-2534). É a causa da reação negativa da V4 no P8 da
  versão de 19 tipos (D-2403).
- Medido no notebook (TQS V25, EST-OP-PROTENDIDAS-5VI, só com a D-2533): fora da faixa 258 → 117; metas D-1880: reações
  59 → 97 %, esforços 82 → 89 %, aço necessário 63 → 89 %, γz 100 %.
- Testes: `test_hiper_modelo_vi_d2533.py`, `test_grelha_linha_na_face_pilar_d2534.py`; testes de grelha, critérios,
  lajes, vigas e pórtico verdes na nuvem.
- Pendências: momento dos pilares internos P5 e P8 no topo (+14 %) no modelo VI; Mk máx das vigas do Tipo com valor
  pequeno; versão de 19 tipos com RPUs (VI.11b2c), que mede a D-2534 no placar.
