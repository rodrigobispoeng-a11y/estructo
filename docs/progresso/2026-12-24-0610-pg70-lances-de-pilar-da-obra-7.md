## 24/12/2026 — PG.70: lances de pilar e listagem da OBRA-7 em um quarto do tempo

- **Problema:** depois dos PG.60 a PG.63 os pilares são a maior etapa do global da OBRA-7 (1.580 s no notebook, com a 2ª ordem
  global e a listagem por bitola).
- **O que custava** (perfil de 24 lances e do pilar mais esbelto): a integração da seção no núcleo sem instruções vetoriais e
  com vetores novos a cada plano; as faixas da 15.9.3 (pilar-parede) ainda em Python; o plano uniforme, que o núcleo pedia ao
  Python a cada busca; o detalhamento de cada arranjo (casco, espessura, distâncias) refeito para o mesmo contorno; o catálogo
  da seção poligonal refeito a cada busca.
- **Correção no núcleo Rust:** `esforcos` e `resultantes` em blocos de 8 pontos, em AVX2 quando o processador tem (a mesma conta
  na mesma ordem, sem FMA; sem AVX2, o mesmo código sem as instruções); v³ só nos pontos com tangente; a razão do momento ao
  contorno (`razao_ao_contorno`, das faixas) e a memória do plano uniforme no `EluNucleo`.
- **Correção no Python:** forma da seção e catálogo poligonal guardados pelo conteúdo do contorno; menor espaçamento livre e
  vizinhas sem calcular todas as distâncias; chave do conteúdo da seção mais barata.
- **Medida na nuvem** (3 processos, mesma entrada, main 5f7451a × este ramo): lances 230 → 74 s, listagem 87 → 10 s; soma dos
  lances 579 → 175 s; o lance mais lento (P520, método geral) 95 → 25 s. Os 1.407 textos (709 lances e a listagem,
  com os motivos dos arranjos recusados) são idênticos. A medida da main teve perfis ao lado em parte do tempo.
- **Não medido:** o notebook, onde a etapa inclui a 2ª ordem global dos pilares (FAVt), que não mudou aqui.
- **Testes:** `test_lances_rapidos_pg70.py` (cada conta × a conta direta escrita no teste) e a razão ao contorno em
  `test_elu_rust_g1c.py` (núcleo × Python, bit a bit), mais os arquivos de teste de seção, núcleo e pilares.
- **Revisão independente:** aprovada (41.400 resultados de seções sorteadas iguais em bytes aos da main, também com o caminho sem
  AVX2); da lista dela entrou o teto da memória do plano uniforme.
- **Roteiro:** `tools/bench/lances_pg70.py`.
- **Fila:** 2ª ordem global dos pilares (FAVt dos três pórticos) no notebook; ~185 s entre as flechas e o fim do global; flechas.
