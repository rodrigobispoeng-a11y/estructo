# 2026-11-23 00:40 — Adicionar corte, texto da faixa de estribos, editor maximizado e sem quadriculado

Pedidos do Eng. Rodrigo (23/11/2026).
- «Adicionar corte» (grupo Viga): clique ao longo da viga; nome sugerido = letra seguinte (Enter confirma) ou nome dado;
  `Viga.cortes_extras` → `VigaEntrada.cortes_extras` → `armacao.cortes` (CORTE_PEDIDO); o corte é desenhado ao lado
  dos existentes, com o símbolo na elevação. Os pedidos não entram na escolha automática do corte do vão.
- Textos da faixa de estribos afastados da linha (acima y + 0,09; abaixo y − 0,27).
- Vista do documento sem o quadriculado por padrão; editor de armaduras abre maximizado.
- Testes: `tests/test_corte_no_editor_viga.py` (à mão: em s = 1,00 m, 4 barras em cima e 3 embaixo).
- Capturas: `ARM-corte-novo.png`, `ARM-faixa-texto.png`.
