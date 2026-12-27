## 26/12/2026 — AS.5g: degraus como contenção lateral das longarinas

- `estructo/aco/contencao_degraus.py`: força e rigidez da contenção de torção que o degrau dá (NBR 8800:2024, 4.12.3.6), tombamento das duas longarinas juntas e flambagem delas de
  lado como barra composta. Nova linha «Degraus que travam a longarina» no relatório «Perfis de aço».
- Conferido por contas à mão, por autovalores (as duas longarinas com os degraus e uma longarina com molas de torção) e por um modelo de cascas da ligação
  (`tools/bench/cascas_do_degrau.py`).
- Achado: numa escada reta de 10 m com patamares e longarinas U 8" × 17,10, cada longarina passa (0,71), mas as duas juntas não (1,24). Com U 10" passa (0,67).

Pendências: fila AS.5e.
