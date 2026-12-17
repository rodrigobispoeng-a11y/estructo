## 17/12/2026 — Número da primeira folha da lista de emissão (OBRA-14, pranchas a partir da 037)

- Pedido do Eng. Rodrigo: «emissão das pranchas com numeração sequencial a partir da folha 037».
- `modelo.Edificio.primeira_folha` (padrão 1): a lista de emissão é numerada a partir dele no carimbo («n/N»), no código
  da folha (`carimbo.numero_da_folha`) e nas chamadas de detalhe (`chamada_detalhe.numero_da_folha`).
- `tools/emitir_obra.py`: `--primeira-folha N` e `--conteudo «Armação de vigas protendidas»` (só as folhas desse
  conteúdo, na ordem da lista, numeradas em sequência).
- Teste: `test_carimbo_p7b.py::test_numeracao_a_partir_da_primeira_folha` (037/038 à mão).
- Pendente: o campo ainda não aparece na tela da lista de emissão.
