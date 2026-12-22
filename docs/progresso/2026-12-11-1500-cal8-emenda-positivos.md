## 11/12/2026 — CAL.8 calibração do detalhamento: emenda dos positivos corridos sobre o apoio (D-1829)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.8 (empilhada na CAL.7, #1386).
- Achado: onde a cadeia de positivos iguais da D-1828 parte por passar de 12 m, cada barra parava 10φ além da face e
  um reforço curto cobria o meio do apoio (V29 da OBRA-3 R02 no P9, 2 ø10 C=75); o TQS sobrepõe as duas barras.
- Mudou: `vigas.armacao._juntar_positivos` recebe `emenda` e guarda os apoios onde a cadeia parte só pelos 12 m;
  `emenda_no_apoio` em `_armar_viga` (critério `vigas_emendar_positivos_apoio`, `ParametrosArmacao
  .emendar_positivos_apoio`): traspasse ℓ0t = 2·ℓb,nec ≥ ℓ0t,mín centrado no eixo (9.5.2.2.1, 18.3.2.4), ℓb,nec pela
  razão Md/MRd da decalada no apoio, cada ponta ≥ 10φ além da face; passando de 12 m, fica como estava.
- Medido (nuvem): OBRA-2 3 414,0 → 3 414,7 kg (TQS 3 882), 5 vigas; OBRA-3 R02 2 891,1 → 2 890,6 kg (TQS 2 826), 3 vigas;
  nenhum aviso novo. O TQS leva cada barra ~30φ além da face (traspasse 60φ − largura); fica na D-1829.
- Teste: `tests/test_emenda_positivos_cal8_d1829.py` (2 × 6,5 m: só gravidade ℓ0t,mín 28,25 → 30 cm, de 6,35 a 6,65 m;
  com +22 kN·m constante, ℓb,nec = 47,08·22/47,61 → ℓ0t 45 cm e sem reforço; emenda que não cabe em 12 m não muda nada).
- Ok visual do Eng. Rodrigo em 11/12/2026 14h45 UTC («Aprovar como está»). Fila: 30φ do TQS nos apoios internos sem continuidade (decisão), juntar parte
  das barras quando a quantidade difere entre vãos, estribos cortados nas cargas concentradas, grampos da V107.
