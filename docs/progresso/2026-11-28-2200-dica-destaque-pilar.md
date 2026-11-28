## 28/11/2026 — Editor de armaduras: dica do ferro e destaque cruzado seção ↔ detalhe (edição rápida de pilares do TQS V26)

- Mouse sobre um ferro no editor de armaduras: dica «N1 1 ø 10» ou «Estribo N3 20 ø 5» (no TQS, «P1 1 ø 10»; aqui a
  posição é a do escritório).
- Ferro ou texto «N<k>» escolhido: acendem também os outros ferros da mesma marca e o que o detalhe desenhou no conjunto
  dela (barras da seção, linha da faixa na elevação), com o brilho da pré-seleção. Vale em todos os editores de
  armadura, não só no de pilares.
- Domínio: `ferramentas_ferro.dica_do_ferro` e `mesma_marca`. Testes: `tests/test_dica_destaque_pilar.py` (2).
  Captura: `docs/capturas/destaque-cruzado-pilar.png` (N1 e N3 escolhidos no P1).
- Com isso a lista «Depois» do MAPA-COMANDOS fica concluída.
- Grip do texto do ferro (grips «no meio e no texto» do TQS V26, último pendente da seção «Já equivalentes» do mapa):
  a chamada inteira escolhida ganha um grip na primeira palavra, e arrastá-lo (ou clicar e clicar no ponto) leva o
  bloco todo, sem mudar o ferro. O grip do meio do corpo já existia. Teste em `tests/test_dica_destaque_pilar.py`.
