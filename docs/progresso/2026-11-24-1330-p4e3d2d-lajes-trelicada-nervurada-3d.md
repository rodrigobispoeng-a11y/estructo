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
- AGUARDA VALIDAÇÃO: ok visual, opções da D-553 e a correção do item 8.
