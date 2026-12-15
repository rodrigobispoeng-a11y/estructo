## 15/12/2026 19h00 — VI.11z8: peso próprio da treliçada na grelha pela seção (D-2331)

- Item: validação da obra-padrão (VI.11), reações do Piso 2.
- Mudou: `cargas.carregar_grelha` põe o PP da laje treliçada barra a barra pela seção (`_pp_da_trelicada_pela_secao`),
  critério `grelha_pp_trelicada_pela_secao` (padrão sim, como o FOR0004M.GRE do TQS V26). Fixture
  `pp_trelicada_pela_area_antes_d2331` para os oráculos antigos (sem mudar oráculo).
- Roteiros: `tools/bench/reacoes_grelha_pilares.py --por-no` (reação de cada apoio do pilar), `gre_tqs_solver.py` guarda
  a rigidez para a linha de influência de uma reação.
- Pendências: D-2326 (vigas retangulares ao lado da treliçada) ainda desligada; P16 Permanente +9 % (metade é o
  arredondamento do .GRE); P5 −2,4 % e P7 −3,5 % (Variável).
