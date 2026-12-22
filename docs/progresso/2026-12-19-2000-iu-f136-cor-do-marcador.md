## 19/12/2026 — IU.F136: cor do marcador sem refazer o esquema (1º movimento depois de um comando)

Frente do modelador (Osnap ≤ 5 ms). Série nova no `medir_modelador.py`, «1º movimento depois de um comando» (o desfazer
da série move um pilar, desfaz e volta ao lançamento). No LAZER da OBRA-7 o movimento custava 12–18 ms, e o
`mouseMoveEvent` 7–8 ms de CPU. As referências do snap já estavam prontas (`tools/bench/refs_snap.py`: ~8 ms no LAZER,
~4,6 no TÉRREO, só quando vencidas). O que pesava era `_cores_do_esquema`, chamado a cada leitura de
`cores["marcador"]` fora do redesenho (até 6 por movimento: prévia, faixa, marcador, elástico, leitura do cursor).

**O que mudou:** `DesenhoPlantaMixin.cor_do_marcador()` devolve a cor de apoio da tela (`cores_da_grade()`, a mesma
de `cores["marcador"]`: o marcador não está no esquema e segue o tema). `cursor.py` e `enchimentos.py` usam ela.

**Testes:** `tests/test_cor_do_marcador_f136.py`: a cor é a do esquema no fundo claro e escuro, nos estados modelador,
verificação e fôrmas, com e sem as cores fixas do redesenho; mover o cursor no lançamento do pilar não refaz o esquema e
a prévia sai na cor (mutação conferida: com a leitura antiga o teste falha). 533 testes da planta, cursor e
lançamento passam.

**Medidas (CPU do `mouseMoveEvent`, A/B alternado × base, 2 rodadas):** 1º movimento depois do comando LAZER 8/7 →
4/4, TÉRREO 6–7 → 4 ms; prévia do pilar e da viga 5–6 → 2–4 ms. O total na janela oscila mais que isso na nuvem
(1º quadro do 1º movimento LAZER 10–12 → 7–9 ms).

**Pendências:** as referências do snap ainda custam ~8 ms no LAZER quando vencidas (agrupar 0,7, somar 1,7, fim 1,3,
filtro das figuras visíveis 1,4 ms por `visivel_no_modelo` a cada figura).
