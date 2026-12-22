## 20/12/2026 — IU.F152: ajuste das lajes do comando mais curto

Frente do modelador. No notebook, apagar viga no LAZER da OBRA-7 importada com o 3D ficou em 52–55 ms (meta 50) e o
`ajustar_lajes` era o maior pedaço do domínio (~18,5 ms lá, ~6 na nuvem). Partes na nuvem
(`tools/bench/ajustar_lajes_partes.py`): condições de abrir das ~10 lajes vizinhas ~2,9 ms (cobertura 1,3, apoio 1,6),
seções dos pilares 1,1, eixos 2 × 0,5, deepcopy do «antes» da L407 (nervurada e cargas lineares) ~0,5.

**O que mudou:** `contorno_lajes._abre_pelos_lados` (as duas condições lado a lado; longe do que mudou a cobertura e a
parcela de apoio são as mesmas antes e depois, o argumento do M8 aplicado a cada lado; apoio de depois só nos lados
paralelos a um trecho mexido); `_EixosComCaixas` (trechos perto do contorno por numpy) e `para_contorno` na triagem das
faixas; `elementos.lances_no_nivel_de_todos` pelos índices das ocorrências; «antes» da laje aberta raso.

**Medidas (nuvem, A/B × main, n=30, `apagar_viga_partes.py`):** ajuste 5,9 → 4,3 ms; domínio 11,1 → 9,4 ms. No
notebook espera-se ~3× isso (~5 ms a menos).

**Provas:** `tests/test_ajuste_lajes_lados_iu_f152.py` (oráculo: o ajuste de antes, comando a comando, no edifício-modelo;
triagens sorteadas; «antes» raso sem valor partilhado com o modelo depois de executar, desfazer e refazer).
`tools/bench/ajustar_lajes_iguais.py` × main: iguais os 1.140 comandos de 11 obras (PYTHONHASHSEED=0).

**Pendências:** remedir no notebook com o núcleo novo; no ajuste sobram as seções dos pilares (~0,45 ms) e os eixos.
