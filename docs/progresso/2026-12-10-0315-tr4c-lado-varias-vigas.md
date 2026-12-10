## 10/12/2026 — TR.4c Treliçada com lado sobre várias vigas (a «borda livre» das obras reais)

- As treliçadas recusadas como borda livre (FERNANDO L202, OBRA-2 L112, REGIANE L205, OBRA-3 L107) não tinham borda
  livre: o lado de apoio é feito de duas ou três vigas em seguida, uma delas com um pilar no meio (P7 da L202). O
  painel (`lajes.painel.painel`) passa a aceitar o lado coberto por várias vigas, somando as seções dos pilares que o
  lado atravessa (`_varias_vigas`, D-1440). WELINGTON L103 já passava desde a reimportação da TR.4.
- OBRA-2 L112 sai igual ao TREFER do TQS (16 vigotas de 366 cm, 1 ø5 adicional); FERNANDO L202 com 14 vigotas de 441
  cm (TQS 441 a 445) e adicional mais pesado que o do TQS V22 (fica para a TR.4b, D-1436).
- Censo nas obras do lote: só restam as recusas de negativo que não cabe (TR.4, PR #1160, e TR.4b).
- Testes: tests/test_trelicada_lado_varias_vigas_tr4c.py (5, oráculos à mão).
