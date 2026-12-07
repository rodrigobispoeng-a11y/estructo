## 07/12/2026 — ID.1c: título e escala do detalhe recusado na posição do detalhe armado

Pedido do Eng. Rodrigo (07/12/2026 01h07 Cuiabá): «mantenha o título e escala na posição original do elemento».

- `impossivel_dimensionar._cabecalho`: sapata e corrida (nome e «(ESCALA 1:N)» à esquerda, acima da planta, como
  `sapata_desenho`), bloco (idem com a escala de 3 mm e «PLANTA» na face esquerda, `bloco_desenho`), muro
  («(ESCALA)», «<trecho>  L = <c> cm», «MURO DE ARRIMO EM <tipologia> H=<H>», `muro_desenho`), viga (nome e «b/h»
  acima da elevação, sem escala escrita, `viga_desenho`) e pilar (nome em cima, «1:25» embaixo, `pilar_desenho`).
- Teste `test_titulo_e_escala_na_posicao_do_detalhe_armado`; capturas docs/capturas/id-1-*.png refeitas.
