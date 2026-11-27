# 27/11/2026 03h40 UTC — Iniciais nos níveis dos detalhes

Pedido do Eng. Rodrigo (26/11/2026 23h16 Cuiabá): nos níveis do pavimento (fundação, térreo...), opção nos critérios de
escrever só as iniciais (FUN, TER, SUP, TIP, COB).

- Critério `detalhamento_nome_nivel` (Detalhamento; aparece em Armações, Pilares e Desenho): «Nome completo» (padrão) ou
  «Iniciais (FUN, TER, TIP, COB)».
- `modelo.iniciais_do_nivel`: 3 primeiras letras da primeira palavra, sem acento, com o número da ocorrência colado
  («Tipo 3» → TIP3, «1º Subsolo» → SUB1), para dois níveis não repetirem o texto.
- Aplicado no detalhe de pilares (modelo do escritório e desenho anterior); o nome completo continua sendo a chave dos
  lances, só o texto muda. Texto continua alinhado pela direita no fim da marca do nível.
- Testes: `tests/test_nome_nivel_iniciais.py`; contagem de critérios de Pilares 50 → 51.
- Pendência: o corte esquemático dos Dados do edifício (PR #622, outra frente) ainda escreve o nome completo.
