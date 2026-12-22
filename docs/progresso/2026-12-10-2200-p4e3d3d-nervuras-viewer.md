## 10/12/2026 — P.4e3d3d Nervuras das barras no viewer web

- Pedido do Eng. Rodrigo (thread «ARMADURA REALISTA NO 3D»): nervuras só de perto, sem pesar obras grandes; depois do
  ok da vista 3D (P.4e3d3) e do render (P.4e3d3b/c), o viewer web ganha a mesma camada («pode seguir», 10/12).
- `bim/viewer/fonte/13a-nervuras.js`: `raioNervurado`, eixo com transporte paralelo, trechos de 25 cm e a escolha
  `noAlcance` são o `colisao.nervuras` em JS (mesmas constantes, D-1640). O tubo liso continua por baixo; a casca
  (núcleo 1,004 R, 40 lados, 10 anéis por passo) liga 120 ms depois que a câmera para, do trecho mais perto ao mais
  longe até 1 milhão de triângulos, feita em fatias de 40 ms (a tela não trava) e guardada para as próximas paradas.
- `tubos` guarda o eixo, a cor e o id de cada barra; a camada é desenhada e escolhida (clique) com as barras,
  respeita pavimentos/camadas visíveis e a caixa de corte (o shader recorta).
- Luz: a do Trimble vem quase do olho e apagava o relevo; só nas nervuras uma 2ª luz de cima/lado modula o tom
  (média ≈ 1, o mesmo tom do tubo liso em volta) e dá um brilho curto (`relevo`, `luz2` no shader).
- Testes: `tests/test_viewer_nervuras.py` (raio JS × Python em toda a grade, CA-50 e CA-60; casca de um trecho reto;
  alcance à mão 8,45 px a 1 m e 2,82 px a 3 m).
- Capturas: `docs/capturas/P.4e3d3d-viewer-{longe,medio,perto,perto-detalhe}.png` (edifício-exemplo, Chromium com
  SwiftShader).
- Aprovado pelo Eng. Rodrigo em 10/12/2026 («aprovado»).
- Ajuste (Eng. Rodrigo, 10/12 22h10 UTC: «algumas barras ainda ficam lisas mesmo com a vista próxima»): o orçamento
  acabava em ~25 trechos (cada trecho de ø12,5 com 10 anéis por passo custa ~23 mil triângulos). Agora os anéis por
  passo seguem o tamanho na tela (4 até 10 px, 6 até 24 px, 10 acima, `aneisNerv`) e o orçamento é 1,5 milhão: na
  vista do pilar do exemplo, 73 de 73 trechos ao alcance ganham nervuras (antes 25).
