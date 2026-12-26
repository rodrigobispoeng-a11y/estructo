## 10/12/2026 — OBRA-3 R02: pilar que nasce em branco sólido e vigas no menor formato

- Pedido do Eng. Rodrigo (10/12/2026, 014): o pilar que nasce sobre pilar que morre ou sobre viga com desnível leva
  hachura sólida branca (parte `fundo_nasce`, cor verdadeira branca no DXF; branca no PDF), que tapa o cinza
  (`exportar_dxf._nasce_sobre_cinza`, `planta_dxf.PARTE_FUNDO_NASCE`, `saida_folha`).
- Decisão do Eng. Rodrigo (cartão de 10/12/2026): a folha nova de vigas vai para o menor formato em que os detalhes
  cabem numa folha só, até o mínimo dos critérios (`menor_formato_vigas`, `formato_minimo_vigas` = A2;
  `gerar_folhas._no_menor_formato`). Ático (031) e Hall (021) em A2, como a entrega 030 e 019; Térreo segue em A1.
- Testes: tests/test_forma_atico_10_12.py, tests/test_criterios_pranchas.py.
  test_pe_da_folha_das_protendidas_com_os_tipicos_da_biblioteca já falhava antes (biblioteca local com as notas).
