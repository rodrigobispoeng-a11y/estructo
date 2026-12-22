## 10/12/2026 — fila sempre em lote

Pedido do Eng. Rodrigo (10/12/2026, 23h28 UTC): «agrupe os PRs para serem mesclados juntos e otimizar o fluxo»; regra
absoluta: sempre que possível, mesclar em lote.

Diagnóstico (rodadas do `testes.yml` de 10/12, 17h–23h30 UTC):
- das 18h às 22h36 quase tudo saiu um a um («fila PR #N»): cada PR chegava sozinho à fila, ao fim do seu pré-teste, e
  ia um a um na hora; três foram um a um juntos às 22h12 (#1228, #1268, #1272) em vez de num lote;
- os um a um mesclados durante o lote #1238/#1239 mudaram a main e o #1239 não mesclou (conflito); o lote empilhado
  #1269/#1272, verde, ficou esperando o #1239 e os dois voltaram a outro lote;
- os empilhados (#1262, #1267, #1279, #1281) nunca entravam: a fila só olhava PR com base main, e o repositório não
  apaga o ramo mesclado, então a base não muda sozinha;
- às 23h28 duas filas quase juntas dispararam dois lotes empilhados com o #1274 nos dois, movendo o `fila/lote2` ao
  mesmo tempo.

O que mudou (`tools/ci/fila.py`):
- empilhados entram na fila logo depois do PR de baixo, vão no mesmo lote (ou por cima do lote dele) e são mesclados
  depois dele, com a base mudada para a main; nunca um a um;
- empilhado cujo PR de baixo já mesclou (lote ou um a um) tem a base mudada para a main e entra no lote;
- pronto sozinho espera o pré-teste dos outros para ir em lote;
- trava `fila/trava` (10 min): uma fila por vez monta lote, e segura a trava até o lote disparado aparecer na API.
- `tests/test_fila_ci.py`: 9 testes novos.

Pendências: o pré-teste (4 partes por PR) disputa os 20 jobs hospedados com o lote (partes 7 e 8 do lote das 23h15
começaram 13 min depois); avaliar pré-teste em 2 partes.
