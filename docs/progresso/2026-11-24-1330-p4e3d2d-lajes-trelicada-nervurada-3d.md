## 24/11/2026 13h30 UTC — P.4e3d2d: lajes treliçada e nervurada no 3D realista

- `laje_desenho._nervuras_3d`: capa, nervuras (trapézio da fôrma), faixas maciças, cubetas e vigotas (treliça,
  adicional) no `lajes_3d`; a planta de montagem da treliçada ganha `lajes_3d`; a tela de cada laje (critério na
  treliçada, mesa na nervurada) vai junto.
- `colocacao.barras_vigotas` (banzos, diagonais soldadas, adicional), `barras_tela`, `_hospedeiros_nervuras` e
  `_enchimentos`; barras por nervura lado a lado ou empilhadas (18.3.2.2).
- `ocorrencias.ENCHIMENTO`: enchimento não é concreto (C5), mas a face encostada nele não conta para o cobrimento;
  lajes ficam fora do C4 (D-152). A cena pinta o enchimento em branco translúcido.
- Correção: com dobra na ponta, o eixo da perna fica ø/2 para dentro da cota de fora a fora (oráculo da fatia 3
  ajustado, aguarda validação, D-553 item 8).
- Achados (D-553): banzo superior da TR12 a 1,5 cm do topo; dobra do negativo no enchimento; cruzamento dos
  negativos nos cantos da nervurada.
- Testes: `tests/test_armadura_3d_laje_nervurada.py`. Capturas: `docs/capturas/P.4e3d2d-*.png`.
- Ok visual do Eng. Rodrigo em 24/11/2026 13h26 UTC (D-553 itens 1, 2, 8, 10 e 11 decididos).

### 24/11/2026 13h30 UTC — ajustes pedidos pelo Eng. Rodrigo

- Base pré-moldada da vigota (13 × 3) no 3D, peça própria (`ocorrencias.PRE_MOLDADO`, cinza mais escuro); a nervura
  moldada no local começa no topo dela.
- D-553 item 1 (opção A): banzos inferiores no cobrimento de fábrica (critério novo `lajes_trelicada_cobrimento_vigota`,
  1,5 cm), só no 3D; o C3 das barras dentro da peça pré-moldada usa esse cobrimento.
- D-553 item 2b: negativo da treliçada e da nervurada sem dobra no vão (só a dobra na viga de borda; continuidade reta),
  no detalhe e no 3D (`armacao.armar(negativo_dobra_no_vao=False)`, `armar_continuidade(dobra_no_vao=False)`).
- D-553 item 9 (hipótese): na treliçada os negativos apoiam na tela.
- Item 8 (oráculo da maciça, −0,06685) aprovado.
- D-553 item 10 (13h20 UTC): cobrimento aceito 1,5 cm (laje) e 1,3 cm (tela) no 3D, critérios novos; na treliçada o negativo no topo do banzo superior e a tela por cima.
- D-553 item 11: C2 desligado entre as armaduras da laje (`Barra3D.sem_c2`).
- Ok visual dado em 24/11 13h26 UTC.
