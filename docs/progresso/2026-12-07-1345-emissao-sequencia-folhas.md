## 07/12/2026 — Emissão de ponta a ponta: sequência das folhas, código claro, marca d'água, lista e corte

- Pedidos do Eng. Rodrigo (07/12, 12h16–12h24 Cuiabá), thread «EMISSÃO» («Emissão de ponta a ponta»).
- O que mudou:
  - Sequência fixa das folhas (`emissao.chave_da_sequencia`): perspectivas, locação (fôrma da Fundação, título
    «Planta de locação»), fundações, pilares, por pavimento de baixo para cima (fôrmas, vigas, lajes, lajes
    protendidas, escadas...), cortes e memorial. «Gerar detalhamento» ordena a lista enquanto nada foi emitido;
    depois, as novas vão para o fim. Botão «Numerar pela sequência do projeto» na lista de emissão.
  - Conteúdo novo «Armação de lajes protendidas» (cabos e elevações de cabos vão para folha própria) e «Cortes».
  - Número «nn/NN» e código (`carimbo.codigo_da_folha`) na lista e na aba da folha; marca d'água clara com número,
    código, estado e título sobre a folha, só na tela (não seleciona, não plota, fora do PDF e do DXF).
  - Lista de emissão: filtro por tipo e classificação clicando no cabeçalho (só reorganiza a vista).
  - Corte esquemático: livre nas reservas «corte» e «detalhes típicos» (não fica vermelho); «Largura do corte…»
    no menu (50–100 %, só o prédio afina, alturas e textos iguais; `corte_esquematico.comprimir_x`).
  - Emissão do edifício-modelo (26 folhas) e correções do que saiu errado: sapatas da planta de locação pretas no
    PDF (agora cinza, modo `cinzas` nas plantas), cabeçalho da tabela de consumo sobreposto (colunas pela largura do
    texto), folhas de continuação numeradas entre pavimentos («vigas 3» no Tipo), título da locação.
- Testes: `tests/test_emissao_sequencia_07_12.py` (9) e os da emissão/folha ajustados à coluna nova.
- Pendências: título da planta no Térreo e na Fundação (vem do modelo); tarja «não liberado» sobre textos do
  carimbo; folhas com pouco conteúdo.
