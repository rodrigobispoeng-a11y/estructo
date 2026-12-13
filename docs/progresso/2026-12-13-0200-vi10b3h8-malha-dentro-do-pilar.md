## 13/12/2026 — VI.10b3h8 malha da laje dentro do pilar e transferência além da ponta da viga (D-2125)

- Item: fila (1) da VI.10b3h7: malha inteira dentro do pilar-parede (as duas direções e as nervuras), remedindo com a
  D-2123 e a D-2124.
- Medido no FOR0006M.GRE do TQS V26 (OBRA-8, 04-TIPO_02): linha que atravessa o pilar segue dentro dele e as faces vão
  ao centroide ou ao apoio da viga mais perto; linha que chega por um lado só fica com o G11. Estructo com o critério
  igual em 17 dos 20 pilares.
- Mudou: critério `grelha_malha_dentro_do_pilar` (padrão 0, D-2125); `transferencia._Portico.na_viga` leva o nó da
  grelha até 1 m além da ponta da viga à ponta da barra (antes a planta inteira saía do pórtico com a D-2124).
- Medido: main 309/215; + D-2123 304/220; + D-2124 304/220 (o 252 da VI.10b3h7 era a grelha fora do pórtico);
  + D-2125 302/222. V333 no P13 melhora (R máx 222 → 174, TQS 120); V335 no P11 passa do TQS.
- Teste: `tests/test_grelha_malha_dentro_do_pilar_d2125.py`; testes de grelha e de transferência passando.
- Pendências: linhas da malha na coordenada do TQS perto dos pilares-parede (P21, P11, P9), V325 no P3, V335 no P11.
