## 28/11/2026 — Ajustes pedidos pelo Eng. Rodrigo nas lajes nervuradas (#708)

- Região maciça/capitel: a armadura vai até a face das cubetas vizinhas e cobre toda a faixa maciça
  (`caixa_ate_as_cubetas`), não só a caixa da região (commit e1e89d4).
- Estribos das nervuras: na planta positiva, a faixa leva um hexágono com o número do desenho (1, 2, ...) no lugar da
  chamada; abaixo da planta, em «ESTRIBOS DAS NERVURAS», o croqui com o mesmo hexágono em cima e a descrição completa
  do ferro embaixo («4x2 N6 ø 5 C/13 C=34»). `Ferro.simbolo_detalhe`, `fd.simbolo_hexagono`.
- Testes: test_laje_nervurada_estribos (hexágono e número na planta, descrição no detalhe), macico e lisa (29 passam).

Pendências: ok visual do Eng. Rodrigo (RV-708).
