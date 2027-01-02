## 01/01/2027 — Fila: lote empilhado sobre lote de baixo que não passou não segura a fila

- O lote das 22h02 (#2987, #2992) foi cortado nos 55 min às 23h03. O lote empilhado das 22h55 (#2991, #2995 sobre
  ele) nunca mescla: `_mesclar_empilhados_verdes` exige o lote de baixo verde e inteiro na main. Mesmo assim ele
  contava como «lote em curso», e a fila esperou ele acabar (~45 min) com seis PRs `pronto` parados.
- `lotes_em_curso` deixa de contar o lote empilhado cujo lote de baixo acabou sem passar (`lote_de_baixo_morto`:
  vermelho, cancelado ou cortado, sem rodada com os mesmos membros em curso). A fila monta o lote seguinte na hora,
  com os membros dele também. Nada é cancelado: a rodada inútil termina sozinha.
- Testes em tests/test_fila_ci.py (lote de baixo cortado; lote de baixo rodando ou verde).
