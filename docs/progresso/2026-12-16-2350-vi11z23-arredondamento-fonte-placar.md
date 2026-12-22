## 16/12/2026 — VI.11z23: placar desconta o arredondamento da listagem do TQS (D-2354)

- **Item:** VI.11 obra-padrão × TQS, os 11 esforços restantes do placar 54.
- **O que mudou:** `Linha.arredondamento` (meia unidade da casa que a listagem imprime, TOLERÂNCIAS v1 seção 1),
  preenchido pelos comparadores de pilares (CARPIL) e de vigas (VGESFS); `placar.calcular` o desconta junto da folga da
  D-2353. `tools/bench/momentos_pilares_rsx.py --criterio` (os mesmos critérios da rodada).
- **Medido:** placar 55 (`obra-padrao/placar55`): esforços 1585 → 1590/1596 (pilares 0 fora); o resto igual. Com as 3
  casas do .GRE ligadas (`placar55-tres-casas`): vigas 588/588 e reações 268/268, mas VTN 17 fora (1578): critério
  segue desligado.
- **Teste:** `tests/test_placar_arredondamento_fonte_d2354.py`.
- **Pendências:** as 6 vigas e a V10 na V5 (arredondamento do .GRE, D-2353/D-2354), cartão ao Eng. Rodrigo; fila: P7
  (linha x = 4,8625 do travamento que o Estructo não cria).
