## 17/12/2026 — Número da primeira folha da lista de emissão (OBRA-14, pranchas a partir da 037)

- Pedido do Eng. Rodrigo: «emissão das pranchas com numeração sequencial a partir da folha 037».
- `modelo.Edificio.primeira_folha` (padrão 1): a lista de emissão é numerada a partir dele no carimbo («n/N»), no código
  da folha (`carimbo.numero_da_folha`) e nas chamadas de detalhe (`chamada_detalhe.numero_da_folha`).
- `tools/emitir_obra.py`: `--primeira-folha N` e `--conteudo «Armação de vigas protendidas»` (só as folhas desse
  conteúdo, na ordem da lista, numeradas em sequência).
- Teste: `test_carimbo_p7b.py::test_numeracao_a_partir_da_primeira_folha` (037/038 à mão).
- Pendente: o campo ainda não aparece na tela da lista de emissão.

### D-1762: vigas protendidas igualadas no TQS

- O título «Va=Vb» do desenho do TQS iguala as protendidas no Estructo; a igualada leva o cabo da primeira.
- Testes: `test_vigas_protendidas_igualadas_tqs_d1762.py` (3 novos); subconjunto TQS/vigas/protensão passando.

### D-1763 e protendida que não dimensiona

- `vigas_do_modelo`: a protendida que não dimensiona sai com a tarja «IMPOSSÍVEL DIMENSIONAR» e o aviso (antes sumia).
- `vigas/entrada.sem_apoios_contidos` (D-1763): apoio contido em outro na ponta sai da lista.
- Testes: `test_entrada_apoio_contido_d1763.py` (3 novos); subconjunto viga/entrada/protensão/armação passando.
