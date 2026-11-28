## 28/11/2026 — Vista 3D: caixa de corte livre

Pedido do Eng. Rodrigo (28/11/2026): «Quero poder criar caixas de cortes na vista 3D», «De forma livre».

O que mudou:
- `CaixaCorte` aceita `eixos` (três vetores unitários ortogonais): a caixa girada, com `minimo`/`maximo` nas
  coordenadas dela, `cantos()` e os seis planos nesses eixos. `caixa_dos_cantos` refaz a caixa a partir dos 8 cantos
  do manipulador do VTK (Gram-Schmidt). O filtro de visíveis usa os planos quando a caixa é livre.
- Vista salva: o corte «caixa» guarda `eixos` quando a caixa é livre (validados).
- Vista 3D, menu Corte: «Caixa de corte livre (2 cliques)». Dois cliques no modelo dão os cantos opostos em planta
  (lado mínimo 0,5 m); a altura é a do que aparece, com a folga da caixa. O manipulador da caixa livre gira (arrasto
  no meio de uma face); Esc cancela antes do segundo clique. A «Caixa de corte» de sempre continua alinhada.
- Testes: `tests/test_caixa_corte_livre.py` (oráculo à mão: caixa girada 45°); menu do corte em
  `test_barra_agrupada` com o item novo.
- Capturas: `docs/capturas/VIS-caixa-corte-livre.png` e `VIS-caixa-corte-livre-topo.png` (caixa girada 30°).

Pendências:
- Cartão aberto: caixas salvas com nome e caixa como figura da folha de perspectivas.
- Ok visual do Eng. Rodrigo.
