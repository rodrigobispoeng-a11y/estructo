# 27/11/2026 — P.6j3b/c Sapata corrida sob parede no modelo

- Construtiva do topo: Ø 8 fixo (resposta do Eng. Rodrigo na D-621), reta da inferior paralela e perna até apoiar
  na malha inferior (pedido «pode aumentar até o limite em que não houver interferência»).
- Tipo «Corrida» na sapata (`carga_linear`, `largura_parede`), validação própria, `sapata_corrida` pelo eixo da
  parede; comando Fundações › Sapata corrida (janela com B calculada e cliques como o muro, um trecho por corrida).
- Processamento: `calcular_corrida` (ProcessamentoSapatas.corridas) e a linha na tabela de resultados; detalhe pelo
  `dados_da_corrida` (sem arranques, sem cota do comprimento da parede).
- Testes do item: test_sapata_corrida_modelo (7), superior_construtiva, janela_sapata (expectativa da construtiva),
  p6i1 (tipo inválido de exemplo trocado: «Corrida» virou tipo válido). Suíte completa só depois do ok.
- Pendências: D-622 aberta; corrida sob pilar-parede (P.6j3d); captura da fatia 2.
