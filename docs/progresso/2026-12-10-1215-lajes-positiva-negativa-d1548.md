## 10/12/2026 — D-1548 lajes: positiva e negativa sempre em folhas separadas

- Pedido do Eng. Rodrigo (12h03–12h04 UTC): uma folha para a positiva e outra para a negativa em todo pavimento,
  menos na laje muito pequena (a da planta ampliada a 1:25); pavimentos diferentes nunca juntos.
- `laje_desenho.separar_positiva_e_negativa`, chamada em `_documentos_do_pavimento`.
- OBRA-2 Ático: 1 folha A1 (negativa e positiva lado a lado) → 2 folhas A2 (positiva, negativa). OBRA-3 Ático (L401,
  1:25) e Hall sem mudança.
- Teste novo e `test_pavimento_sem_trelicada_tambem_em_duas_folhas` (EO.4) trocado pela decisão.
