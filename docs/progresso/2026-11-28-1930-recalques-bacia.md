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
- D-725 aberta com as hipóteses.
- Testes: `tests/test_recalque_estacas_fundacalc.py` (6), `tests/test_recalques_fundacao.py` (7).
- Captura: `docs/capturas/recalques-bacia.png` (edifício-exemplo com uma sondagem sintética só no script de captura).

Pendências: o edifício-exemplo não tem sondagem; resposta da D-725 (combinação e limite); interação entre blocos e
entre bloco e sapata fora (D-725 item 5).

### 28/11/2026 14h34 (Cuiabá) — bacia em toda a projeção e além
Pedidos: «A superfície nao deveria englobar toda a projeção do edificio?» e «E ampliar uma área maior além da projeção
do edifício». As sapatas da viga alavanca entram (ΔN de Bastos 1.10 e −ΔN/2 da NBR 6122 5.7); a bacia virou o campo do
terreno numa malha com folga (superposição de Steinbrenner; blocos pela sapata equivalente de Terzaghi & Peck), D-725
itens 10 e 11. Testes novos: reação da alavanca e o campo de uma sapata contra Steinbrenner à mão (Bowles 5-16a).

### 28/11/2026 14h48 (Cuiabá) — folga da bacia ajustável
Pedido: «Permita diminuir a extensão dessa superficie». Deslizante «Folga» (0 a 30 m) no grupo Fundação; ao ligar
«Recalques» vale máx(5 m; metade da maior dimensão); 0 = só a projeção das fundações. Só o campo se refaz (os
recalques dos pilares não mudam). Teste no `test_botao_recalques_no_portico`.
