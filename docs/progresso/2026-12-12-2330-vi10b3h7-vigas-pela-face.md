## 12/12/2026 — VI.10b3h7 apoio da viga dentro do pilar-parede e laje cruzando a viga lá dentro (D-2123, D-2124)

- Item: fila (2) da VI.10b3h6 (V333, V335, V320, V311 e V315 do 04-TIPO_02 da OBRA-8 × TQS V26, sem linha dentro da
  viga no TQS) e avaliar ligar o critério das células (D-1941) por padrão.
- Causa medida no FOR0006M.GRE/FOR0001.POR: (1) o apoio da viga que chega pela face fica dentro do pilar, na face menos
  0,3·h (D-2123); (2) a malha da laje continua dentro do pilar-parede e cruza a viga lá dentro, a 5–8 mm do apoio,
  empurrando a ponta da viga para cima (V333 +89, V335 +100, V320 +144 kN no .POR) (D-2124).
- Mudou: critério novo `grelha_laje_cruza_viga_no_pilar` (D-2124, padrão 0). A D-2123 saiu antes de mesclar: a mesma
  regra entrou na main pela D-2031 (#1438, `grelha_apoio_alem_do_desenho`, padrão 1); o teste dela agora confere a D-2031.
- Medido (pórtico, 04-TIPO_02, com `grelha_nervurada_celulas_tqs`): main 309 dentro / 215 fora; + D-2123 304/220;
  + D-2124 252/273 (V333 R no P13 222 → 106 kN, TQS 120; o resto do andar piora sem a malha inteira dentro do pilar).
- Critério das células por padrão: NÃO. Com ele ligado por padrão 41 testes falham (oráculos medidos no Mod-Padrão e
  no EST-CT-D4 do TQS: nervurada, capitel K.3d5n, faixas de borda S.5d5, laje lisa, flechas); fica por edifício.
- Teste: `tests/test_grelha_viga_pela_face_d2123.py` (6 testes, oráculos à mão); testes da grelha relacionados passando.
- Pendência: malha inteira dentro do pilar-parede (fila da D-2124) antes de ligar a D-2124.
