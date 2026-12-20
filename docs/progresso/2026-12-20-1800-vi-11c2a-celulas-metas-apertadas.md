# VI.11c2a — células sem fôrma junto do pilar girado e metas apertadas no placar (20/12/2026)

- Medido o critério `grelha_nervurada_celulas_tqs` (D-1941) no modelo de geometria especial: esforços 648 → 681 de
  744. Na obra-padrão principal ele derruba a faixa de borda da L9 do Piso 2 (1596 → 1554): o padrão segue 0 e a
  regra da célula de borda fica na fila (D-2368).
- Placar (`estructo/tqs/placar.py`): coluna «Meta apertada / Dentro dela» (esforços e reações 2 %, aço 5 %), só
  informativa; as metas da D-1880 não mudam. Obra-padrão: esforços 1584/1596, reações 267/268, aço 535/536.
- Roteiro novo `tools/bench/nos_grelha_diferenca.py` (nós que só um lado tem).
- Testes: `tests/test_placar_metas_apertadas_d2368.py` (oráculo à mão).
- Pendências: VI.11c2b (canto do pilar girado, nó junto da face do P3, célula de borda da Atex, lance 1).
