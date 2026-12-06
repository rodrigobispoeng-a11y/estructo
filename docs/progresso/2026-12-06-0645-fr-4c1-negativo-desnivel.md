## 06/12/2026 — FR.4c1: negativo sobre a viga de desnível em duas barras ancoradas (D-1166)

- `lajes.armacao.armar_continuidade_desnivel`: sobre a viga entre duas lajes maciças com desnível ≥ 1 cm, o negativo de
  continuidade vira duas barras, uma de cada laje, com o maior entre a regra da continuidade e ℓx/4 da própria laje
  para dentro dela e ancoradas na viga (reta até a face de fora menos o cobrimento e dobra para baixo de máx(h − 2c;
  15 cm; ℓb,nec − trecho na viga)); C submúltiplo de 12 m. Aviso na laje. Critérios `lajes_desnivel_negativo_separado`
  (ligado) e `lajes_desnivel_negativo_minimo` (1 cm).
- Testes: tests/test_franca_fr4c_negativo_desnivel.py (10; oráculo à mão de trechos e pontas: [6, 99, 15] e
  [15, 99, 6]; ℓb 0,50 → dobra 33). 664 testes de lajes, conferência e critérios passam.
- Capturas: docs/capturas/FR.4c.png (Térreo do exemplo, L1 rebaixada 10 cm; antes e depois) e
  /mnt/project-files/estructo/franca/fr4/. O exemplo não muda (a única laje rebaixada, L7 do Tipo, fica fora da planta).
- Revisor reprovou a 1.ª rodada (faixa editada refazia a barra reta; ℓb em boa aderência; dobra sem conferir a altura da viga; memória calada): faixa editada não se aplica com aviso, ℓb em má aderência, aviso se a dobra passa do fundo da viga, linha na memória.
- Fila: FR.4c2 (estribo da viga de desnível).
