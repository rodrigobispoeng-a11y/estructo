## 25/12/2026 — VI.11e6e: altura útil e taxa da punção da laje lisa como o TQS; arranjo do circular comparado

**O que mudou**
- Altura útil da punção = h − cobrimento − 1,0 cm nas duas direções (D-3020, critério `puncao_altura_util_tqs`): 18,5 cm no EST-OP-LAJES-PUN, como o TQS; antes 17,7.
- No pilar de bordo, a barra negativa que acaba no bordo conta na taxa ρ; faixas sobrepostas contam uma vez (D-3021).
- Tensão em C′ dos 36 pilares: de 1,02–1,13 para 0,95–1,00 da do TQS. P3 circular: de 4 para 3 linhas, como o TQS.
- Arranjo do circular comparado e mantido (D-3022): o do TQS deixa sem barra o lado de dentro da laje.
- Roteiro `tools/bench/puncao_arranjo_tqs.py`: lê as barras de punção do ARC####.DWG.

**Oráculo:** textos dos desenhos do TQS e contagem de barras à mão (`tests/test_puncao_altura_util_d3020.py`). Os módulos escritos com a camada real usam a fixture `puncao_altura_util_camadas`, com o
oráculo igual.

**Reprocessar** as lajes lisas e nervuradas com capitel; reemitir os detalhes de punção.

**Pendências:** negativo desenhado em dobro na laje lisa com pilares desalinhados (D-3021).
