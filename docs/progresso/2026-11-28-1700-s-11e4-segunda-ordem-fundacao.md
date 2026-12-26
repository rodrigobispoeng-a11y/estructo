## 28/11/2026 — S.11e4 2ª ordem global nas ações da fundação e nas lâminas

### O que mudou

- `analitico/combinacoes.acoes_na_fundacao` aceita o mapa da 2ª ordem global (`segunda_ordem`): as combinações de ELU
  com tombamento saem com 0,95·γz (15.7.2) ou com o P-Δ (ADR-0015), com o nome da original; as de serviço ficam de
  1ª ordem; combinação sem 2ª ordem válida é recusada (S6-SEGUNDA-ORDEM-RECUSADA), como nos pilares.
- `aplicacoes/pilares_do_modelo.segunda_ordem_do_projeto`: o mapa e os resultados com os casos do P-Δ pelo critério
  `p_delta_aplicar`, usado agora pelos pilares, pelas sapatas (`combinacoes_das_sapatas`) e pelos blocos (`processar`).
  Antes a fundação recebia a reação de 1ª ordem mesmo onde a base do pilar já vinha com o γz (D-374).
- Lâminas dos pilares-parede discretizados: já passam pelo mesmo caminho das estações (`_estacoes_de_pilar`, com a
  correção N·Δ da S.11e2 em cada barra de lâmina); nada a mudar. O dimensionamento do pilar discretizado usa a soma
  em `esforcos_de_pilares`; `esforcos_de_laminas` ainda não tem consumidor fora dos testes.
- Mudança de comportamento: com γz acima de 1,3 no modo «nunca», ou com o P-Δ instável, sapatas e blocos agora param
  com S6-SEGUNDA-ORDEM-RECUSADA (antes saíam de 1ª ordem sem aviso); o processamento global mostra o erro na janela de
  ocorrências.

### Oráculos

- Pilar 20 × 60 do `test_estabilidade_favt` à mão: com o P-Δ, momento na base = 1,4·M + 0,84·F·L + N·u_h, V = 0,84·F,
  N = 560 kN; com o γz, 0,95·γz·0,84·F·L − 1,4·5; combinação fora do mapa igual à de 1ª ordem.

### Pendências

- D-374 aberta: conferir no TQS se as combinações de serviço da fundação levam 2ª ordem (CT-11).
- No processamento global a 2ª ordem é recalculada por pilares, sapatas e blocos (três vezes); otimizar se pesar no
  modo «sempre».
- Próximo: S.11e3 (comparação com o PORALF, CT-11, vento ligado, D-368).
