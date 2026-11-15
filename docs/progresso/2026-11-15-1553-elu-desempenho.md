## 15/11/2026 — Desempenho do ELU da seção (dimensionamento dos pilares do modelo)

- O que mudou: o ELU (`elu.py`: limites, plano de ruína, curvas N-M e Mx-My, aproveitamentos) passa a usar
  `integracao.resultantes`, que devolve só N, Mx e My. A integral de Green do concreto vai até o grau 1
  (N e momentos) e as barras são somadas em vetores por aço; a tangente 3×3, que o ELU não usa, deixa de ser
  calculada. `esforcos` fica igual para quem precisa da tangente (equilíbrio, momento-curvatura).
- Resultado: no P1 do edifício-modelo (dois primeiros lances, comparação na mesma máquina, duas rodadas)
  o dimensionamento caiu de cerca de 54 s para cerca de 25 s por lance (2,2×), com arranjo e aproveitamentos
  idênticos até o último dígito (com aços diferentes, a ordem das somas pode mudar o arredondamento, ~1e-16 relativo).
- Teste: `test_resultantes_sem_tangente_a_mao_e_iguais_a_esforcos` (compressão uniforme à mão e igualdade com
  `esforcos` em três planos inclinados). Testes de seção, ELU, pilar, oblíqua e curvatura verdes.
- Pendências: o modelo inteiro ainda leva cerca de 1 h; próximos passos são guardar extremos e escala da
  seção entre chamadas e reduzir o número de planos testados por lance.

### Lance a lance em paralelo (mesma data)

- `dimensionar_pilares(..., processos=n)` e `processar_pilares(..., processos=n)`: a primeira passada (cada lance
  independente) roda num `ProcessPoolExecutor` com o edifício carregado uma vez por processo; a uniformização entre
  lances segue serial. Padrão 1 (sem mudança para quem chama). Teste `test_paralelo_igual_ao_serial` (lento): mesmo
  resultado, inclusive o `repr`, com 2 processos.
- Pendência: passar `processos` no `pilares_do_modelo.dimensionar` e no `tools/exemplo_3d.py` (arquivos da frente
  de Emitir até o PR dela mesclar).
