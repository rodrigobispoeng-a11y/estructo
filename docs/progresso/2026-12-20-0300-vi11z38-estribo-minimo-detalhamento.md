## 20/12/2026 — VI.11z38: espaçamento mínimo dos estribos no detalhamento, 12 cm e o eepmin do TQS (D-2364)

- **O que mudou:** padrão de `vigas_estribo_s_minimo` 7 → 12 cm (decisão do Eng. Rodrigo);
  `tqs/criterios_pasta._ler_ins_vigas` leva o eepmin do PRJ-0001.INS também a esse critério na obra importada.
- **Medida:** obra-padrão sem mudança (nenhum estribo abaixo de 11 cm com 7 ou 10 cm de mínimo, pickle das vigas).
- **Testes:** `tests/test_tqs_ins_vigas_estribo_d2321.py` (7), `tests/test_estribo_s_minimo_d1731.py`, grupos de vigas,
  estribos e importação do TQS (1 477 testes).
- **Pendência:** ok visual antes do `pronto`.
