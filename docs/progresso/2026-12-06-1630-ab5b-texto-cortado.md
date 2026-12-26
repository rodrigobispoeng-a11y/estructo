## 06/12/2026 — AB.5b texto cortado em 1366 px

- Teste novo `tests/test_texto_cortado_ab5.py`: abre o edifício-exemplo em 1366×728, percorre todas as etapas, todas
  as abas do ribbon e o painel de propriedades do pilar e da viga, e acusa botão, rótulo ou lista com texto maior que
  o espaço (rótulos elididos de propósito, chaves e seletores ficam de fora).
- Achados e correções: a lista (QComboBox) reservava duas vezes o lugar da seta (`padding-right` 22 px mais o
  `drop-down` de 20 px); `padding-right` passou a 6 px e o texto ganhou 16 px em todas as listas do programa.
  Opções longas do painel encurtadas (`textos_tela.TEXTOS_CURTOS`): «Pilar ou fundação» e «Todas as plantas»;
  a dica da lista mostra o texto inteiro.
- Captura: /mnt/project-files/estructo/aparencia-botoes/texto-cortado/AB5b-painel-pilar-1366.png.
