## 14/12/2026 — VI.11f ponta plastificada da laje sobre a viga de 1 cm (D-2239)

- `grelha_comprimento_plastificado`: padrão 0,0001 → 0,01 m, como a seção 17 (I/40) de 1 cm do FOR*M.GRE do TQS V26
  (obra-padrão, Tipo, V10: 12,49 → 12,50 m). A D-377 tinha lido o cpsljp em centímetros.
- Obra-padrão, placar 7a: reações das vigas 50 → 80 %, esforços 68 → 82 % dentro das metas D-1880.
- Teste novo `tests/test_grelha_plastificacao_d2239.py`; oráculos da ponta antiga fixados por `plastificado_antes_d2239`.
