## 28/11/2026 — Recalques da fundação, bacia de recalques e distorção angular

Pedidos do Eng. Rodrigo (thread «TQS vs ESTRUCTO»): «Tambem os de distorção angular em blocos com múltiplos pilares» e
«uma bacia de recalques, mostrando os recalques na fundação, distorção angular entre pilares, etc».

O que mudou:
- `estructo/fundacoes/estacas/fundacalc/recalque.py`: o recalque de estaca do FundaCalc (Aoki & Lopes, 1975) portado
  sem mudança, com os testes de oráculo dele; acrescentado `recalques_do_bloco` (estacas reais, carga de cada uma).
- `estructo/fundacoes/recalques.py`: recalque de cada pilar na quase permanente; sapatas pelo SapataCalc (Steinbrenner,
  pressão líquida, interação entre sapatas), blocos pelo FundaCalc com o bloco rígido (plano de mínimos quadrados das
  estacas); a sondagem mais próxima; distorção β entre vizinhos (Delaunay) e no mesmo bloco/sapata contra 1/500.
- Visualizador de esforços, grupo «Fundação»: botão «Recalques» (ícone próprio `recalques.svg`): bacia em cor com
  isolinhas e «Diagrama em pé», linhas de distorção verdes/vermelhas com 1/n, estacas na cor do recalque, tabela de
  pilares e distorções. Liga/desliga com «Tensões no solo».
- D-722 aberta com as hipóteses.
- Testes: `tests/test_recalque_estacas_fundacalc.py` (6), `tests/test_recalques_fundacao.py` (7).
- Captura: `docs/capturas/recalques-bacia.png` (edifício-exemplo com uma sondagem sintética só no script de captura).

Pendências: o edifício-exemplo não tem sondagem; resposta da D-722 (combinação e limite); interação entre blocos e
entre bloco e sapata fora (D-722 item 5).
