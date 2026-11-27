## 27/11/2026 — P.6j3b/c Sapata corrida sob parede no modelo

- Construtiva do topo: Ø 8 fixo (resposta do Eng. Rodrigo na D-621), reta da inferior paralela e perna até apoiar
  na malha inferior (pedido «pode aumentar até o limite em que não houver interferência»).
- Tipo «Corrida» na sapata (`carga_linear`, `largura_parede`), validação própria, `sapata_corrida` pelo eixo da
  parede; comando Fundações › Sapata corrida (janela com B calculada e cliques como o muro, um trecho por corrida).
- Processamento: `calcular_corrida` (ProcessamentoSapatas.corridas) e a linha na tabela de resultados; detalhe pelo
  `dados_da_corrida` (sem arranques, sem cota do comprimento da parede).
- Testes do item: test_sapata_corrida_modelo (7), superior_construtiva, janela_sapata (expectativa da construtiva),
  p6i1 (tipo inválido de exemplo trocado: «Corrida» virou tipo válido). Suíte completa só depois do ok.
- Pendências: D-622 aberta; corrida sob pilar-parede (P.6j3d); captura da fatia 2.

## P.6j3d Sob pilar-parede (mesmo dia)

- `corrida.calcular` com momento transversal e envoltória de combinações (`cargas_k`, `cargas_d`), oráculo à mão
  B = 1,55 m com m = 20 kN·m/m; `sapata_corrida_sob_pilar`; `cargas_por_metro` e `calcular_corrida` pelo pórtico;
  detalhe com o pilar e os arranques; a janela da corrida ganha «Sob: Parede / Pilar-parede».
- Testes do item: test_sapata_corrida (8), test_sapata_corrida_modelo (10); suíte das sapatas (só os arquivos de
  sapata) passando.

## P.6j2 Associada na resultante sem divisa (mesmo dia)

- «Centrar a base na resultante» sem divisa: quando a medida atual não cobre o pilar mais afastado da resultante, a
  base cresce até a menor aba atual (oráculo à mão em test_sapata_associada_divisa). Captura 12: P1 12 tf e P2 33 tf,
  base 5,20 → 7,05 m, pressão 164 → 76 kPa (a resultante fica perto do P2 e a base passa 2,2 m dele).

## P.6j3e Paredes de cima e corrida em L (resposta do Eng. Rodrigo na D-622)

- `carga_das_paredes_acima`; carga None na corrida sob parede = a das paredes de cima (processamento e janela).
- `sapata_corrida_em_l`, `Sapata.eixo_parede`, `largura_da_corrida`; detalhe `corrida_l_desenho` (N1..N4, um
  contorno só, corte A-A, croquis, tabela); o global detalha as corridas em L (`documentos_corridas_l`); rótulo da
  planta com largura/comprimento do eixo.
- Testes do item: test_sapata_corrida_l (7); o teste do comando passa a esperar o L em três cliques em esquadro.
