# 25/11/2026 03h20 UTC — Folha da lista de emissão: Pan, enquadrar, menu, Redistribuir, Sair e salvar

Pedidos do Eng. Rodrigo (thread «EMISSÃO», 24/11 23h15 Cuiabá).

O que mudou:
- Pan com a roda pressionada: o arrasto da vista (`VistaFolha.arrastar(ponto, pixel)`) tinha o mesmo nome do Pan
  da `VistaDesenho2D` (`arrastar(dx, dy)`) e o escondia; passou a `arrastar_vista`. Dois cliques na roda enquadram a
  folha inteira (o comportamento do editor de armaduras, que agora chega à folha).
- Seção transversal sem as barras em corte na folha: `grupo_do_documento` juntava os itens do Qt de cima para baixo e
  invertia o empilhamento; a hachura cheia da seção (primeira no DXF) ficava por cima das barras e do estribo. Agora a
  ordem é a do DXF (o mesmo do DXF e do PDF emitidos, que já saíam certos).
- Delete com um detalhe escolhido tira o detalhe da folha (o atalho global de Delete da janela engolia a tecla).
- Menu do botão direito sobre o detalhe: Abrir no editor, Mover, Copiar, Excluir. Mover/Copiar como no CAD: o
  detalhe segue o cursor a partir do ponto clicado, clique esquerdo coloca, Esc cancela.
- «Redistribuir» (`montagem.redistribuir`): reorganiza as vistas que já estão na folha pela regra da montagem
  automática (ordem natural do nome, ou maior primeiro com «Otimizar a área útil»), mantendo escala e recorte; um
  Ctrl+Z desfaz.
- «Sair e salvar»: grava o projeto (pede o arquivo se for o primeiro) e fecha a aba da folha.

Testes: `tests/test_folha_navegacao_25_11.py` (novo) e `tests/test_folha_p7c.py` (só o nome `arrastar_vista`).
Capturas: `docs/capturas/emissao-*.png`.

Pendências: validação visual do Rodrigo.
