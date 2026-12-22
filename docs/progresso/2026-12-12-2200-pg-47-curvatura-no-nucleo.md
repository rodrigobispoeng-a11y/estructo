## 12/12/2026 — PG.47 Curvatura da lei da seção do método geral no núcleo

2º diagnóstico de desempenho (item G1): com o Newton no núcleo (PG.46), o tempo dos pilares estava na cola em Python
em volta dele (`LeiSecao2D._curvatura`, o resíduo inicial, a `_geometria`). A curvatura com plano inicial passou
inteira para o núcleo (`LeiNucleo.curvatura`): resíduo inicial, Newton, `_excesso`, inversa da tangente e autovalores
da flexibilidade, com `np.linalg.inv` e `np.linalg.eigvalsh` pelos laços dos gufuncs do próprio numpy (conferidos
antes do uso). Casos fora da cobertura (plano uniforme, sistema singular) seguem na conta em Python.

Medida (nuvem, OBRA-3 P9/P13/P21, dois processos lado a lado): 87,0 → 69,7 s (−20 %), sha 4b82a56fc783 igual.
Teste: `tests/test_curvatura_rust_pg47.py` (3 seções, 3 normais, com e sem fluência, 720 pontos, bit a bit e tipo).
