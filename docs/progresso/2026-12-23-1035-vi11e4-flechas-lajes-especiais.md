## 23/12/2026 — VI.11e4: flechas das lajes especiais na grelha não linear como o TQS (D-2630)

- **Rodada no TQS V26.8:** grelha não linear completa do EST-OP-LAJES, do EST-OP-LAJES-UNF e do EST-OP-PROTENDIDAS-5V, com o critério
  devolvido ao original no fim.
- **O que mudou:** as barras de nervura, de treliçada, de capitel e de borda partem da seção cheia (a redução da grelha elástica não vale
  na não linear); a viga sem mesa na grelha fissura como retangular; a laje atravessada por uma RPU não fissura (critério novo
  `grelha_nl_laje_protendida`, com aviso quando passa do momento de fissuração).
- **Medido com o aço do TQS:** nervuradas ±0,2 %, treliçadas até 0,9 %, com capitel até 1,4 %, unidirecional até 0,3 %, protendida 0,0 %. Antes,
  +4, +18, +34, −2 e +45 %. Com as forças de alívio da protensão, até 3,5 % (0,5 mm).
- **Efeito nas obras:** as flechas dessas lajes diminuem, mais nas lisas com capitel e nas protendidas.
- **Testes:** `tests/test_grelha_nl_lajes_especiais_d2630.py`. Saiu o teste da D-2605 que fixava a borda reduzida fora do caso conferido:
  a rodada mostrou que o TQS usa a seção cheia também ali.
- **Roteiros:** `tools/tqs_ponte/grelha_nl_no_tqs.py`, `tools/bench/rigidez_grelha_nl_tqs.py` e `flecha_fissurada_cargas.py`.
- **Pendências:** vigotas justapostas (VI.11e5); a nervura ao lado do furo da treliçada segue mais flexível que a do TQS (D-2559).
