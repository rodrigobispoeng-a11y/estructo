## 07/12/2026 — EO.5: pilares compactos, carimbo com dados da obra e código com siglas do escritório

Pedido do Eng. Rodrigo (07/12, comparação da emissão da OBRA-3 com a entrega real), PR #1096.

- Pilares importados do TQS: os pisos do desenho são casados com os lances do Estructo pela altura
  (`tqs.armadura_pilares.mapa_dos_pisos`); o TQS não numera o pavimento que o pilar só atravessa, e o lance dele cobre
  dois do Estructo (estribos e grampos divididos pela altura, `dividir`). Os 13 pilares sem detalhe voltaram.
- Vertical dos pilares em 1:50 por padrão (D-1352, decidida). Nível com o nome curto do pavimento (D-1351).
- Nível do lance com topo fora da planta (T.10h) pelo nome do pavimento, não o id; pé do pilar abaixo do pavimento
  mais baixo com o nome dele (TOPO-FUND), como a entrega.
- Código: sem sigla de obra quando o critério está vazio; sigla do pavimento pelo nome, editável na lista de
  pavimentos; data dd/mm/aaaa no carimbo (D-1350).
- `tools/emitir_obra.py --obra`: dados da obra de um JSON do material privado.

Pendências: pilar que atravessa pavimento sem viga/laje vira um lance (decisão do Eng. Rodrigo, fatia própria);
assunto das folhas de pilares (cartão aberto); «1o Andar» dentro das reservas do DXF do TQS (fatia de reservas).
