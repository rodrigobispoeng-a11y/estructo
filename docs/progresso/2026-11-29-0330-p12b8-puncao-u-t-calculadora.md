## 29/11/2026 — P.12b8 Punção isolada: pilares em U e em T

Pedido (coordenador, 29/11/2026): levar à calculadora isolada de punção os pilares em U e em T do P.6d8 (#759),
pelo mesmo motor do edifício, com o detalhe na tela. O L já estava (P.12b6); o pilar girado não se aplica à
calculadora (ela trabalha no sistema do pilar, que é o mesmo do detalhe do girado, D-492).

O que mudou:
- `puncao/calculadora.py`: `DadosPuncaoIsolada.forma` ("U"/"T"), `esp_alma`, `esp_abas` (abas do U ou mesa do T) e
  `lado` (N, S, L, O: para onde se volta a boca do U ou a mesa do T). A seção é a do lançamento
  (`geometria.solidos.poligono_abas`), girada de 0°, 180° ou ±90°, e entra no CalcPunc como
  `calc.Pilar(secao=..., forma=...)`, o mesmo caminho do pilar do modelo. `contorno_da_secao` para o croqui.
- Tela: a forma num seletor só (Retangular, Circular, Em L, Em U, Em T) no lugar das duas caixas de marcar; só os
  campos da forma escolhida aparecem; croqui da seção no CG, com x e y, a borda livre da posição tracejada em vermelho
  e as aberturas, atualizado a cada campo (mostra o motivo quando a seção não fecha).
- Borda livre na boca do U ou no pé do T: o motor recusa com a mensagem da D-493 (item 2), que aparece na tela.
- Quando o cálculo falha, a direita limpa o resumo, a memória e o detalhe (antes ficava o resultado anterior, como se
  fosse dos dados atuais).
- Testes: `tests/test_calculadora_puncao_p12b8.py` (oráculo à mão do U 80 × 50: u(C) = 260, u(C′) = 260 + 60π,
  e* = 4,286 cm, Wp = 18 362,39 cm², K = 0,4875, τSd = 0,31246 MPa, em pé e deitado; T 60 × 60 nas 4 orientações:
  u(C) = 120 + 2√2000; borda na alma; recusas; detalhe sem colisões nas 4 orientações × 3 armaduras; tela). O teste de
  tela do P.12b6 passou a usar o seletor de forma.
- Capturas: `docs/capturas/P12b8-*.png`.

Revisor independente: APROVADO. Ok visual do Eng. Rodrigo em 28/11/2026 23h17 (Cuiabá). Item concluído.
