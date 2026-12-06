## 06/12/2026 — K.3d5n: malha da grelha no capitel da nervurada como o TQS

- Item: K.3d5n (achado A1 do fechamento do CT-D4).
- O que mudou: critério `grelha_capitel_malha_tqs` (padrão 0). Ligado, a grelha da nervurada bidirecional põe
  linhas também nos centros das fôrmas do maciço do capitel e das células sem fôrma em volta, com a largura
  W/(n − 1) no capitel (metade na borda) e o retângulo (intereixo − bw) × h sem torção fora dele, como o .GRE do TQS
  V26 (regra medida em D-1082). Linhas parciais só dividem a largura e só criam nó onde existem.
- Medido no edifício de teste: carga total igual; P7/P9 My da Permanente na grelha do Piso 2 sobe cerca de 30 %.
- Oráculo à mão: `tests/test_grelha_capitel_malha_tqs_k3d5n.py`.
- Pendências: rodada no TQS e no Estructo com o critério ligado para medir A2/A5 e decidir o padrão.
