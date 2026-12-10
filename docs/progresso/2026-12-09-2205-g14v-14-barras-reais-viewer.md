## 10/12/2026 — G14V.14 barras do viewer com a geometria real da vista 3D

- Achado do Eng. Rodrigo: no viewer com armaduras as barras saíam distorcidas. Causa: o viewer fazia um tubo de 8 lados
  só sobre os cantos da poligonal, sem os arcos das dobras, e esticava o anel de cada quina (até 2×): gancho de 135° do
  estribo achatado, quinas vivas, estribo aberto no fechamento.
- Agora o viewer refaz o eixo da vista 3D (`colisao.cena.eixo_de_exibicao` sobre `barra3d.curva`: cada canto vira arco
  de raio r = D/2 + ø/2, pino da NBR 6118 9.4.2.3 / 9.4.6.1, a cada 7,5°) no `eixoReal` do viewer.html e varre a seção
  de 24 lados com transporte paralelo, tampa nas pontas e estribo fechado sem emenda, como `cena.tubo`.
- Vão ao viewer só os cantos e o r de cada barra (`BarraIFC` passou a levar `fechada`, `uso` e `pino`): o arquivo do
  edifício-exemplo foi de 1,28 para 1,31 MB (mandar o eixo amostrado do Python dava 4,27 MB). Barra que a curva recusa
  vai pela poligonal (r = 0). O IFC não muda.
- Teste `tests/test_viewer_barras_reais.py`: o `eixoReal` roda no Node e tem de dar os mesmos pontos (± 1 µm) do eixo da
  vista 3D (estribo fechado, ganchos a 90°, gancho de 135°); r à mão (estribo ø5 CA-60 → 10 mm; ø16 CA-50 → 48 mm).
- Pendência: ok visual do Rodrigo (capturas lado a lado antes × depois × vista 3D).
