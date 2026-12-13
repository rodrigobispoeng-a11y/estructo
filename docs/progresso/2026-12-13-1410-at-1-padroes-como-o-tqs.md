## 13/12/2026 — AT.1: padrões de análise e dimensionamento como o TQS (D-2240)

- Regra do Eng. Rodrigo (13/12/2026): análise e dimensionamento seguem as escolhas do TQS por padrão; nossas opções
  ficam como critério desligado; detalhamento continua livre. Depois da validação, cada troca é revista pela norma.
- Padrões trocados: `grelha_largura_faixa_malha`, `grelha_mola_secao_varia_tqs`, `grelha_nervura_ate_a_face`,
  `grelha_capitel_malha_tqs`, `grelha_carga_capitel_tqs` (0 → 1); `portico_mesa_meia_distancia` (1 → 0).
- Critérios novos: `puncao_protensao` (Não, como o TQS) e `lajes_prot_cortante_com_protensao` (Não; hipótese
  conservadora na D-2240).
- Testes: oráculos intactos; testes do padrão antigo fixam o critério; teste novo da cortante da RPU no padrão.
- Pendências: fator do hiperestático (D-1231) e flecha diferida (D-823) quando a regra do TQS for lida; medição nas
  obras do placar fica com a thread da obra-padrão.
