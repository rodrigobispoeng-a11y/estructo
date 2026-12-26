## 06/12/2026 — LP.4: botões grandes com ícone no editor de lajes protendidas

- Pedido do Eng. Rodrigo (06/12, 11h27 Cuiabá): seguir as regras de design da thread «Aparência e botões» (AB.1),
  com botões grandes, desenhos e símbolos para cada ferramenta do editor.
- Cada comando do editor ganhou um ícone próprio: 42 SVG novos `tema/icones/lp_*.svg` na grade 24, com traço 1,5,
  cabo em petróleo e dois tons do tema. Reaproveitados: apagar, renumerar e perdas.
- Os botões passaram a ter ícone de 32 px, rótulo embaixo em até duas linhas (`ribbon.quebrar_rotulo`) e a
  propriedade `grande` da QSS do ribbon. Os grupos não cortam mais o título.
- O «Perfil do cabo» e o «Catálogo de perfil» foram para uma aba nova, Perfil, para a Elevação caber em 1366 px.
  As abas agora são Geral, Planta, Elevação, Perfil e Cabos.
- Capturas: lajes-protendidas/capturas-estructo/lp-botoes-*.png.
