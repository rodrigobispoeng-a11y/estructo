## 23/12/2026 — VI.11e3i: estribo da faixa maciça ao lado do furo

A faixa maciça da nervurada unidirecional com VSd > VRd1 só avisava. Agora tem o estribo calculado, desenhado e na memória (D-2610).

- Referência: o .FAT do TQS (faixas de cisalhamento), lido pela primeira vez (`docs/inventario/TQS-LAJES-FAT.md`). Das faixas maciças do
  modelo, ele lista só a tira de 7,5 cm da L5, em dois trechos de 30 cm; o Estructo chega aos mesmos, com VSd 1,2 % acima.
- L5: 3 grampos ø 5 C/16 em cada canto do furo (a mínima governa). Faixa mais larga: estribo fechado ou linhas de grampos.
- Planta: hexágono com linha de chamada; os outros textos não mudam de lugar. O detalhe entra no quadro de estribos.
- `tools/bench/cisalhamento_lajes_tqs.py` compara o .FAT com o Estructo, trecho a trecho.
- Revisão independente: com carga 1,8 a 2,5 vezes maior o último estribo passava do fim da faixa. Agora o espaçamento diminui até ele
  caber; os avisos falam da faixa, e o critério de 2 ramos avisa quando não cabe.

Capturas: `docs/capturas/VI.11e3i-*.png`. Testes: `test_laje_faixa_macica_estribo_d2610.py`.

Pendências: nas nervuras junto do furo os estribos vão do apoio ao furo (2 m); o TQS arma só 30 cm. Fica para a próxima fatia.
