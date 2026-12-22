## 11/12/2026 — CA3D.3 cobrimento da longarina junto da espiral (D-782 a)

- Decisão do Eng. Rodrigo (cartão, 11/12 13h15 UTC): «Cobrimento da longarina 6 cm».
- `fundacoes/cortinas/longarina.armaduras`: c = máx(o da viga; `cobrimento_junto_da_espiral`), 6 cm no C12.
- `test_cortina_p6h8d`: oráculos à mão refeitos com c = 6 cm (d 0,52; As,nec 2,03; Asw,nec pela fórmula do modelo I,
  4,91 cm²/m; estribo 48 × 48; 86,04 kg).
- «Ferros em 3D» do C12: C1 estribo × espiral 48 → 0 (C1 total 104 → 56: restam arranques × viga de coroamento e
  tirante × armadura da longarina); +6 C3 falsos (cobrimento das barras da estaca medido contra a longarina).
- Captura: capturas/CA3D/4-longarina-c5-x-c6.png (pasta do projeto).
