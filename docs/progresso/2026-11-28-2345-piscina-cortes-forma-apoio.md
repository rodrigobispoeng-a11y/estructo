## 28/11/2026 — Piscina: cortes em planta, planta de fôrmas (PS.5i) e barras do fundo até o apoio

- Cortes do detalhe nas posições escolhidas em planta: comando «Corte da piscina» (aba Piscinas), dois pontos,
  linha ortogonal, letra livre seguinte; o detalhe sai só com os cortes escolhidos (sem eles, os A-A e B-B automáticos).
  Corte inclinado é recusado na validação.
- Planta de fôrmas da piscina (PS.5i), 1:25: paredes, contorno dos fundos, títulos «PA1.1a 20/145», cotas em cadeia
  das faces e total (embaixo e à direita), níveis «FUNDO», «N.A.» e «TOPO DAS PAREDES», marcas dos cortes. Tipo de
  documento próprio `forma_piscina` (pasta Contenções), para não se confundir com a planta de fôrmas do pavimento.
  Teste com contas à mão em `tests/test_piscina_forma.py`.
- Pedido das 17h28 («o ferro horizontal não está indo até o apoio»): na prainha as barras da LF2 paravam na borda
  dela (x = 0,10), sem entrar na PA2, que nasce na LF1. Agora vão até a face de lá do apoio menos o cobrimento
  (`armacao.caixa_de_armacao`): N1 220 cm em vez de 200, no corte e na planta. Teste à mão em `test_piscina_prainha`.
- Teste das etapas atualizado com a aba Piscinas na Geotecnia (PS.3b), que falhava desde então.

Pendências: mostrar os cortes na planta do modelador; piscina elevada em cascas sobre vigas e pilares.
- 28/11 17h43: OK visual do Eng. Rodrigo nas capturas (cortes, fôrmas, apoio).
