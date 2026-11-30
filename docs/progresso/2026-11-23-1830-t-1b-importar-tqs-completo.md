## 23/11/2026 18h30 UTC — T.1b: importar edifício completo do TQS

- Pedido do Eng. Rodrigo (23/11, 14h Cuiabá): resolver o que impede importar um edifício completo (níveis auxiliares,
  escadas, variação de seção). Rodados o Mod-Padrão (sem erros) e o edifício real do escritório (20 erros → 9, todos
  do item 7 da D-523, que espera a decisão dele).
- Importação: viga de seção variável inteira (`secoes_trecho`), trecho nulo, espelho pelo desnível, apoio do pilar
  que nasce (C-05), viga fictícia com DFS por nó e PF (D-523).
- Planta: trecho com seção própria desenhado com a largura dele e a seção escrita sobre ele (`Figura.dimensoes_trecho`).
- Faixa de dúvidas: a D-522 foi usada pelo editor de armaduras; esta frente usa a D-523.
- Testes: `test_importar_ldf`, `test_tqs_edificio_pasta`, `test_importar_tqs_interface`, `test_planta_secao_trecho` e
  os de planta.
