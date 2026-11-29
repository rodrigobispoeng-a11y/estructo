## 29/11/2026 — P.12c-laje5: engaste por lado na calculadora de laje

- O que mudou: a seção «Continuidade» da calculadora de laje virou «Apoios da laje», com um combo por lado (borda
  simples, laje vizinha igual, engaste perfeito). `DadosLajeIsolada.continuidade` aceita um texto (todos os lados) ou
  um dicionário por lado, e `tipo_do_lado`. O engaste põe `grelha_plastifica_lajes_vigas` = 0 com escopo de elemento só
  na viga comum; o critério ganhou o escopo «elemento» e a grelha lê o valor por viga (`plastifica_na_viga`), com a
  sobrescrita nos parâmetros do snapshot. Sem sobrescrita por viga o modelo sai igual.
- Fecha a limitação do D-890: as bordas simples não perdem mais a plastificação quando um lado é engastado.
- Testes: 7 novos (`test_calculadora_laje_engaste_lado.py`), com o método das forças de três vãos no próprio teste;
  o teste de dimensionamento do P.12c-laje3 passou a ly = 12,10 m (motivo no D-893, item 1; oráculo e tolerância
  iguais); os testes de tela usam os combos.
- Dúvidas: D-892 (decisão de escopo por viga), D-893 (duas diferenças da grelha para a frente de análise).
- Pendências: ok visual do Rodrigo nas capturas (muda tela).
