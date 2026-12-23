## 23/12/2026 — PL.10: número do lance como o TQS e LISPIL dos pilares não retangulares

- **O que mudou:** o número do lance nos relatórios de pilares (páginas, SELEC, LISPIL, trilha, PDF e os relatórios do
  edifício) é o do piso do topo, contado do primeiro lance do edifício (`Contexto.numero_do_lance`); os endereços das
  páginas continuam com a numeração interna. A LISPIL dos pilares em L, U, T, poligonais e circulares mostra o arranjo
  equivalente de cada bitola em vez de «SEM ARRANJO». Nenhum dimensionamento mudou.
- **Conferência na obra-padrão (TQS V26):** 16/16 pilares com a mesma faixa de lances na SELEC e os mesmos lances na
  LISPIL; P16 de 2 a 8. As,nec do último lance do P1 (L) e do P5 (U) iguais aos do TQS.
- **Testes:** `tests/test_pl10_numeracao_dos_lances.py`; o rótulo do P3 (nasce no Piso 1) no teste do PL.9 passou de
  «Lance 1» a «Lance 2», que é a mudança pedida.
- **Pendências:** PL.11 (arranjo de três telas contra o TQS), D-2573.
