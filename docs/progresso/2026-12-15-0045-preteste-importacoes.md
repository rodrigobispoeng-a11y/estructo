## 15/12/2026 — Pré-teste confere sempre as importações sobrando

- `tools/ci/afetados.py`: `tests/test_sem_importacoes_sobrando.py` (ruff F401, ~1 s) entra em toda escolha do pré-teste,
  como os de nomes de obras e registros. Roteiros novos em `tools/bench` (#1631) não são citados por nenhum teste e só
  caíam no lote.
- `tests/test_fila_ci.py`: a escolha esperada leva o terceiro teste de sempre.
