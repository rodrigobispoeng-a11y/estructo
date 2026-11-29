## 28/11/2026 — P.6d3: punção aberta pelo pilar no editor de armaduras de lajes

- O que mudou: grupo «Punção» › «Punção no pilar» no editor de armaduras de lajes; o clique no pilar calcula a punção
  com a grelha já resolvida no editor e abre a janela `DialogoPuncaoPilar` (posição, FSd na unidade da tela, d, τSd
  nos contornos C e C′, armadura, situação e avisos). Domínio: `do_modelo.pilar_no_ponto` e `do_modelo.resumo`.
  Avisos da punção com vírgula decimal.
- Testes: 3 novos (pilar pelo ponto, linhas do resumo lidas do resultado, editor com clique no P5, no P1 e fora).
  Punção, desenho e editor de lajes: 36 passaram.
- Capturas: /mnt/project-files/estructo/puncao-fatia2/P6d3-*.png. Pendente: ok visual; botão «Detalhar» na janela.
