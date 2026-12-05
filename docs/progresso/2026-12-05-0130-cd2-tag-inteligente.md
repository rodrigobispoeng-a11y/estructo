## 05/12/2026 — CD.2 Tag inteligente

- Pedido do Eng. Rodrigo (04/12/2026 19h17–19h24 Cuiabá): «ao adicionar uma tag inteligente, ela reconhece o elemento
  clicado e insere automaticamente a descrição do elemento, que pode ser um pilar, viga, laje ou ferro», parecida com
  a tag do Detalhe BIM da vista 3D.
- Domínio (`estructo/desenho/tag_inteligente.py`, sem Qt): ferramenta «Tag inteligente» no registro das ferramentas
  do documento. 1º clique na peça (a ponta da chamada fica nela), 2º onde vai o texto, como no Detalhe BIM. Reconhece,
  nesta ordem: o ferro do próprio desenho (chamada do formato do documento, entra no conjunto do ferro, como a «Tag do
  ferro»); no ampliado, o ferro do original dentro da região (fora do conjunto, porque o ferro mora no original);
  na planta de fôrmas, na planta de lajes e no ampliado delas, o pilar, a viga, a laje e os demais elementos do
  pavimento (`planta.figuras_da_planta`), pilar por cima da viga e viga por cima da laje, furo de laje vazio; no
  detalhe de um elemento, o clique num traço que não é ferro dá o elemento do detalhe (`posicao_modelo`). Texto do
  elemento «TÍTULO DIMENSÃO» (D-1101, hipótese).
- Interface: botão «Tag inteligente» na aba Desenhar › Anotações de todo editor de desenho (ícone próprio); o editor
  passa o edifício à ferramenta.
- Testes: `tests/test_tag_inteligente_05_12.py` (12, oráculos à mão no docstring) e a lista de nomes em
  `test_ferramentas_documento`.
- Capturas: `docs/capturas/CD.2-tag-inteligente-editor.png` e `CD.2-tag-inteligente-folha.png` (edifício-exemplo,
  planta do Tipo, DET. A do P6 com tags no P6, V2, V5, L1 e L6).
- Pendências: CD.3 linha de interrupção no editor do ampliado; CD.4 tag viva (o texto acompanha o modelo).
- Ok visual (05/12/2026 00h40 UTC) com o texto numa linha e pedido de quebra de linha (00h41): o duplo clique num
  trecho quebra a linha ali e junta de novo, como na «Tag do ferro». 00h51: as linhas alinhadas à esquerda ou à
  direita conforme o lado da chamada (estilo «tag» da Chamada, aceito na validação e no duplo clique).
