# Rodadas fechadas da ponte Estructo ↔ TQS

Revisão do código, T3 (10/12/2026): os scripts das rodadas PB.4b, PB.5, PB.6, PB.7 e PB.7b saíram de
`tools/tqs_ponte/` para esta pasta. Cada um é o registro de uma rodada já FECHADA (resultado no diário
`docs/progresso/2026-12-06-*`): as mudanças de teste (`mexer`) e o oráculo (`ESPERADO`/`PECAS`) são próprios de cada
rodada, e o pouco que repetem (`preparar`/`main`) não justifica um módulo comum.

Para rodar de novo, o caminho do módulo ganhou `arquivo.`:
`python -m tools.tqs_ponte.arquivo.rodada_pb6 preparar DEST` (os diários antigos citam o caminho sem `arquivo.`).

A rodada em uso (`rodada_pb8.py`, ida e volta das obras) continua em `tools/tqs_ponte/`.
