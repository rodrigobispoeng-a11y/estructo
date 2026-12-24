# TQS: armadura de cisalhamento das lajes (ART####.DWG) e desenhos de estribo

Estudado em 23/12/2026 (TQS V26.8, EST-OP-TRE-SHAFT, D-2547). Só leitura; nenhum arquivo do TQS no repositório.

## Desenho do pavimento
- `TQSExec.TaskSlabDrawings` com `rebarshear=1` grava ART####.DWG (armadura) e com `forcesshear=1` FAT####.DWG (faixas). ARC e FAC são punção.
- Escala do desenho 50. Formas, blocos e shafts; em cada trecho, um hexágono com o número do detalhe e «xN», girados com a direção da peça.
  N é a quantidade do trecho; sem «xN», zero. A soma dos N de um número é a quantidade do detalhe.
- Os detalhes ficam embaixo, dez por fileira, a cada 310 × 300 cm: nome do desenho entre parênteses, «Detalhe» e o hexágono, o estribo e o
  ferro com quantidade, posição, bitola, espaçamento e comprimento. Um detalhe por desenho, bitola e espaçamento.
- O estribo entra com fator 2,5 (1:20). Sem o desenho da seção na pasta do pavimento nem na biblioteca, saem só os textos.

## Desenho do estribo
Nome PPRSLLHHI: prefixo ES; A = 1 ramo, B = 2 ramos; R = retangular, T = trapezoidal; largura e altura em cm; I = ferro inteligente.
Ferro genérico, comprimento pela soma das faces externas. Vértices, cm:

| Seção | Ramos | Lados, na ordem |
|---|---|---|
| 08 × 13, 16, 20 (R) | 1 | 5 (gancho), 5 (base), 13/16/20 (perna), 15 (aba) |
| 08 × 13, 16, 20 (R) | 2 | 15 (aba), perna, 5 (base), perna, 15 (aba); as abas se cruzam |
| 10 × 23 (T) | 1 | 5, 4, 23, 15 |

A altura pedida no nome já vem sem os cobrimentos: 10 na laje de 16 e 7 na nervura de 13 (6 cm a menos, com cobrimento de 2,5 no modelo).

## Armadura de cada trecho (FOR####.FET)
Um registro de 712 bytes por trecho, na ordem do .FAT. Contado do início do nome do desenho (ES…I) para trás, float32: −96 bitola (mm), −92
espaçamento (cm), −88 e −84 x e y (cm), −80 ângulo (°), −40 ramos, −36 largura e −32 altura (cm). A quantidade é o int16 em −108. Leitor:
`tools/bench/cisalhamento_lajes_tqs.py` (`ler_fet`). Regra da escolha na D-2548.
