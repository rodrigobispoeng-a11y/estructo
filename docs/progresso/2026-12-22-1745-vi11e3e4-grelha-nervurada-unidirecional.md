## 22/12/2026 — VI.11e3e4: grelha da nervurada unidirecional como o TQS (D-2550)

- Faixas maciças só nas pontas das nervuras, sem transversais no vão; nervura no retângulo bw × h, sem a mesa; cargas pela largura
  da seção. Critério `grelha_nervurada_uni_faixas_tqs`, ligado por padrão.
- Conferido com o FOR0003M.GRE do modelo-padrão: comprimentos das barras iguais e cargas dentro das 3 casas do arquivo.
- Muda os esforços das obras com nervurada unidirecional que tenham as peças lançadas ou importadas.

- Só vale na laje retangular sem furo, capitel ou peça que falte; nas outras fica a malha com as linhas da capa.
- Placar contra o TQS: 578/266 → 659/185; fora da meta, 239 → 138. Cerca de 26 linhas pioraram (momentos de pilares no lance 1 e
  negativo nas pontas de V6 e V7).

**Pendências:** momentos nas pontas das vigas do vão extremo (VI.11e3e5); dimensionamento da laje (VI.11e3e3).
