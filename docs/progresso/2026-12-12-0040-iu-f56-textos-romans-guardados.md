## 11/12/2026 — IU.F56 textos Romans da tela guardados no item (MS.4e)

- MS.4, prévia do lançamento: cada movimento do mouse repinta a planta; o perfil (OBRA-7, 10 movimentos) mostrou
  `TextoCad.paint` 15,5 mil vezes (1,5 s com o perfil) refazendo os traços de cada texto e os pontos um a um, e o
  `boundingRect` refazendo a largura pelos traços (~60 µs) a cada pedido do Qt.
- `TextoCad.boundingRect` e `TextoCad._tracos` guardam no item a caixa e os polígonos dos traços pelo texto, pela
  fonte e pelo `centrar_linhas`; o `setText`/`setFont` muda a chave e refaz. `paint` desenha os mesmos polígonos com
  a mesma caneta: conferido imagem a imagem (três textos, uma e duas linhas, centrado, depois de trocar o texto).
- Janela (xvfb, 3D aberto): prévia do pilar 1,77 → 1,39 s em 10 movimentos, prévia da viga 1,77 → 1,36 s, zoom
  85 → 55 ms, pan 41 → 32 ms, clicar numa viga 0,37 → 0,31 s. O que sobra na prévia é o quadro do 3D em software
  (`Render` ~67 ms no xvfb; com placa de vídeo é bem menos) e a captura (~10 ms).
