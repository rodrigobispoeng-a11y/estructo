## 26/12/2026 — REV: calculadora protendida e o editor do detalhe dela

Da leitura linha a linha das telas.

- **Detalhe aberto:** mudar os cabos ou as etapas na calculadora não refazia o detalhe ao lado, e o «Detalhe DXF» saía com o cabo antigo. Agora o
  detalhe, a lista de cabos e o «Restaurar» acompanham.
- **Desfazer no editor:** a lista podia mostrar um cabo e as ferramentas editarem outro.
- **Diagramas de tensão (ELS-D, ELS-F, ELU-ATO):** seguiam o caso escolhido nos Esforços (CFREQ virava «variável negativa», ou a etapa 2), sem
  aviso. Mostram sempre o primeiro caso, como na abertura.
- **Tabela do cabo:** valor que não serve ficava escrito, mas o cálculo usava o anterior; agora volta. Editar um ponto não arredonda mais os outros.
- **Etapas:** com a 1ª etapa sem cabo o cálculo a lia como «todos», e o cabo sem etapa ia para a 1ª; a janela não deixa confirmar assim. O cabo
  novo aparece marcado na 1ª etapa, onde o cálculo já o punha.

Testes: `tests/test_vpro_rev_telas.py`.
