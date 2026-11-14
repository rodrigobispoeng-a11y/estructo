## 14/11/2026 — Prancha de armaduras: só a tabela geral, no canto; sem corte; detalhes típicos menores

Pedidos do Eng. Rodrigo de 14/11/2026 04h13–04h15 UTC (capturas anotadas da P.7f e da P.7e).

- As tabelas de ferros e os resumos de cada detalhe não saem na folha; fica só a tabela geral
  (`folha.na_folha(doc, criterios)`, usada no tamanho da vista, na montagem e no DXF/PDF). Com
  «Relação por elemento» ligado nos critérios, as tabelas de cada detalhe voltam.
- Prancha de armadura (conteúdo «Armação de …», `folha.e_armadura`): a tabela geral fica no canto de cima à direita
  (no alto da coluna de notas, 5 mm da moldura); não há reserva do corte esquemático; a faixa de detalhes típicos
  tem 65 mm (hipótese tirada do croqui, D-343) e vai até o carimbo. Critérios novos:
  `tabela_aco_no_canto_armaduras`, `reservar_corte_armaduras`, `altura_detalhes_tipicos_armaduras`.
- `folha.papel_da_folha(folha, criterios)` passa o conteúdo; `folha.cabe_relacao` deixa a tabela na coluna de notas.
- Testes: P.7a, P.7d e P.7f ajustados (oráculos à mão nos comentários), um novo na P.7f.
- Capturas: `docs/capturas/P7f-folha-pdf.png`, `P7e-montagem-automatica.png`.
