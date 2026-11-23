# 2026-11-23 02h10 UTC: pilar no editor de armaduras (pedidos do Eng. Rodrigo, 22/11/2026, noite)

Item: editor de armaduras único, grupo Pilar (PR #573, rascunho).

O que mudou
- Grampo inclinado: o modo manual aceita duas barras que não estão na mesma face nem alinhadas; o grampo vai de uma à
  outra, com a medida pelo eixo + φ + 2φt arredondada para cima ao centímetro (D-513, hipótese conservadora).
- O croqui do grampo deitado fica alinhado com a seção, entre a legenda (N1) e o croqui do estribo.
- Regra geral de espaçamento (texto longe das linhas de ferro e de cota da faixa): chamada da barra 0,4 cm (era 0,3),
  faixa de −0,12 a 0,32 cm (era −0,06 a 0,24), texto da faixa 1,2 cm depois da barra (era 1,0). O oráculo da distância
  da faixa em `test_pilar_detalhe_modelo` passou de 0,3 para 0,44 por esse pedido explícito.
- Ferramentas novas no grupo Pilar: «Ferro em corte» (o símbolo e o croqui do ferro vencendo o lance, com a chamada,
  abrindo coluna à direita), «Barras em círculo» (distribuição polar regular) e «Estribo circular». São edições do
  desenho (ainda não voltam ao modelo do pilar).
- Editor do ferro longitudinal do pilar: escala vertical a 1/4 da horizontal, os pisos de baixo e de cima em linha fina
  cinza médio com o nome, e a cota automática de quanto a ponta passa acima do piso de cima e abaixo do de baixo.
  `aplicacao["niveis"]` em todos os documentos do pilar.

Testes: test_editor_secao_pilar, test_grampo_editor_pilar, test_ferro_pilar_niveis, test_ferramentas_documento,
test_pilar_detalhe_modelo, test_forma_ferro, fatias 1–7 de pilares e test_pilar_desenho passando. Suíte completa só
depois do ok do Eng. Rodrigo.

Pendências: verificação da seção no grupo Pilar (pedido de 22/11, 21h13 Cuiabá); armadura lateral da viga.
