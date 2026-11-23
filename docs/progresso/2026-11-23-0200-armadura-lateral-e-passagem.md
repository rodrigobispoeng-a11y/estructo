# 2026-11-23 02h00 UTC: armadura lateral da viga e cota da passagem editável no ferro do pilar

- Viga: «Armadura lateral» no grupo Viga, com ponto inicial e final, bitola, espaçamento acima e abaixo do CG e dobra
  em cada ponta. A edição fica em `Viga.edicoes_armadura` (modo `armadura_lateral`, `juncao._armadura_lateral`); a pele
  do cálculo que cai no trecho sai. Na elevação e no corte, as barras ficam a partir do CG (D-515). Com duplo clique
  na barra da pele abre a mesma janela. Os novos campos `BarraViga.s_acima` e `s_abaixo` têm padrão 0, que mantém o
  comportamento anterior.
- Pilar: a cota da passagem pelo piso (pedido de 22/11, 21h35) é clicável. O valor novo estica ou encurta o trecho
  vertical e a outra ponta fica onde estava; o comando `editar_forma_ferro` ganhou `deslocar`.
- D-513 e D-514 confirmadas pelo Eng. Rodrigo (22/11, 21h33).

Testes: test_armadura_lateral_viga (oráculos à mão), test_ferro_pilar_niveis (passagem 80 e 40 cm), fatias de viga.
