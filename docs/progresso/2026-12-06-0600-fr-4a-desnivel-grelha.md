## 06/12/2026 — FR.4a: engastamento da laje pelo desnível na grelha (D-1065, D-1164)

- Procedimento França 9504 como opção da grelha: critérios `grelha_desnivel_engaste` (padrão 0 = contínuo, como o
  TQS, D-1065), `grelha_desnivel_limite_articulado` (0,20 m) e `grelha_desnivel_fator_engaste` (0,70).
- Ligado: a ponta da barra de laje sobre a viga com outra laje do outro lado em nível diferente fica articulada
  (desnível ≤ 20 cm, rótula à flexão no eixo) ou com mola de rotação de fator δ (acima), pelo fator de fixação de
  Monforton e Wu (`grelha.fator_com_engaste_parcial`). Aviso K3-DESNIVEL. Balanço (desta laje ou da vizinha) fica
  contínuo; sem trecho da face ao eixo, articula.
- Revisor reprovou a 1.ª rodada (sacada rebaixada virava mecanismo; viga inclinada larga escondia o desnível;
  contínuo sem trecho do lado inseguro): corrigidos, com testes de balanço, viga a 45° de 40 cm e direção y; 2.ª rodada APROVADA (furo da laje vizinha corta a linha; δ = 1 não articula).
- Testes (tests/test_grelha_desnivel_fr4a.py, 21): fator à mão; mola no solver dá M = δ·q·L²/8 (oráculo de Monforton
  e Wu, δ = 0,40, 0,70, 0,95); padrão contínuo; 10 e 20 cm articulam; 30 cm com o fator à mão; vigas de borda sem
  mudança; mesmo nível sem mudança; no solver, articulado zera o momento no eixo e δ = 0,70 fica entre os dois.
- Sem mudança de desenho nem de resultado com o padrão. Próximas: FR.4b (aviso de taxa no trecho rebaixado),
  FR.4c (negativo de cada lado ≥ ℓx/4 e estribo da viga de desnível, ok visual).
