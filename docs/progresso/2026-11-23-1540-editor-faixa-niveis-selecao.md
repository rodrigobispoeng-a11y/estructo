## 23/11/2026 — Editor de armaduras: faixa, níveis, seleção, tabela + resumo, editor comum nas fundações

Pedidos do Eng. Rodrigo (23/11/2026, 11h18 a 11h30 Cuiabá), PR #580:
- Grip da ponta da faixa: só na direção da distribuição (perpendicular ao trecho reto do ferro; no estribo, a da própria
  faixa); opção «Faixa inclinada» no grupo Laje da janela do ferro. A linha de chamada (leader) da ponta e os textos
  centrados na faixa andam junto.
- Grip do meio do ferro com faixa: desliza o ferro e o texto ao longo da faixa.
- Ferro esticado sobre o alinhamento de outro da mesma categoria vai para a fila de fora (passo 0,9 cm de papel).
- Níveis travados ao abrir o editor, menos os dos ferros, 221 (distribuição), 229 e 236 (textos de ferro); só ferros,
  textos de ferro e de faixa, tabela e o desenhado à mão se selecionam (forma de laje e contorno não). Os travados não
  esmaecem no editor.
- «Tabela de ferros» insere a tabela com o resumo de aço embaixo (tipo `tabela_resumo`).
- Romans: «·» desenhado como ponto a meia altura (o «tf·m/m» saía com «?»).
- Sapata, viga alavanca e muro com detalhe gravado abrem no editor de armaduras comum (duplo clique e Armaduras ›).

Testes: tests/test_faixa_grip_leader.py (oráculos à mão), testes de tabela, árvore de detalhes e muro atualizados ao
comportamento pedido.

Pendências: trocar o nível das linhas desenhadas, hachuras com as propriedades do modelador, propriedades na barra
lateral, texto como bloco, pré-seleção e brilho/caixa de seleção.
