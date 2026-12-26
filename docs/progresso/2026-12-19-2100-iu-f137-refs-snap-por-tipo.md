## 19/12/2026 — IU.F137: referências do snap com o filtro do modelo de vista por tipo

Frente do modelador (Osnap ≤ 5 ms). As referências do snap vencem a cada comando e se refazem no 1º movimento com
captura: `tools/bench/refs_snap.py` deu ~8,2 ms no LAZER da OBRA-7, dos quais 1,3–1,4 ms só no filtro das figuras
ocultas pelo modelo de vista (`visivel_no_modelo` a cada uma das ~3.500 figuras).

**O que mudou:** `_referencias_com_linhas`: com tudo visível (`_tudo_visivel_no_modelo`, o caso comum), as figuras
vão como estão; senão, a conferência é guardada por tipo (como no redesenho).

**Testes:** `tests/test_refs_snap_visiveis_f137.py`: as figuras que chegam a `referencias_de_snap` são as da conta de
antes (figura a figura) e as referências as contêm, com o modelo de vista ausente, completo e sem cada categoria
(mutação conferida: passar sempre todas as figuras faz o teste falhar). 134 testes de snap e captura passam.

**Medidas:** `_referencias_com_linhas` (mediana de 30): LAZER 8,2 → 6,6 ms, TÉRREO 4,6 → 4,1 ms.

**Pendências:** o resto é a soma das partes (agrupar as cubetas 0,7, somar 1,7, montar 1,3 ms) e o snap do 1º movimento
ainda passa da meta no LAZER.
