## 30/11/2026 — K.3d5k: trecho rígido da viga dentro do pilar na grelha (D-1078)

- Item: K.3d5k (R4e da ponte: V3 sobre o pilar-parede P6 com cortante de 6–7 kN contra 43–44 kN do TQS).
- O que mudou: `estructo/analitico/grelha.py` (`trechos_rigidos_da_viga`); critérios `grelha_trecho_rigido_vigas`
  (0 no padrão) e `grelha_trecho_rigido_fracao_h` (0,3), na categoria Vigas.
- Teste: `tests/test_grelha_trecho_rigido_k3d5k.py` (face menos 0,3 × 0,50 = 4,15 e 5,85, como o .GRE);
  `tests/test_criterios_por_elemento.py` com os dois critérios (Vigas 55 → 57).
- Resultado com o critério ligado (G, kN): G7 do P6 9,7 → 15,1 (TQS 18,5); molas G11 da parede 12,7 → 9,2 (TQS 4,6).
- Pendências: K.3d5k2 (padrão 1, punção e testes das molas G7 pelo elo rígido); K.3d5l (linha de borda sobre a face
  do P6, com a faixa de borda única da #881).
