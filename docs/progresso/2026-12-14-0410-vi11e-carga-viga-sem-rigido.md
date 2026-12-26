## 14/12/2026 — VI.11e carga da viga fora do trecho rígido no pilar (D-2238)

- `analitico/cargas._distribuir(..., eixo)` e `_eixo_sem_carga_no_rigido`: com o critério novo
  `cargas_viga_sem_carga_no_rigido` (padrão sim, como o FOR*.GRE do TQS), as cargas distribuídas da viga (menos o PP)
  ficam com a densidade do eixo só no trecho deformável, na grelha e no pórtico.
- Obra-padrão, placar 6: equilíbrio das permanentes +3,0 % → +0,45 % (8 de 8 na meta de 1 %); reações 47 % → 50 %.
- Teste novo `tests/test_cargas_viga_sem_rigido_d2238.py`; 8 módulos com oráculo do padrão anterior fixados pela
  fixture `carga_viga_no_rigido_antes_d2238` (oráculos sem mudança).
