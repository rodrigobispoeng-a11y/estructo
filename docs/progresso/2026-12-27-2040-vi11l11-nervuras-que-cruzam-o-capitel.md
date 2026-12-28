## 27/12/2026 — VI.11l11: nervuras em x da laje nervurada lisa como o TQS

- Na Cobertura da EST-OP-LAJES-C50 as nervuras em x pediam 25 % a mais que o TQS. O Estructo punha as quatro que cruzam os capitéis numa faixa à parte; o TQS iguala as 19 numa só.
- Agora elas entram na faixa das outras só no caso lido no TQS: capitel retangular, laje sem furo, barra maciça estreita e nenhum momento positivo dentro do capitel (D-4411).
  Nos outros casos continuam à parte, com mais aço.
- Por nervura: x 3,02 → 2,43 cm² (TQS 2,40) e y 1,91 → 1,85 (TQS 1,82). Faixa a faixa, a Cobertura fica com 2 de 16 fora de 2 %, as duas sem par (abaixo).
- EST-OP-GEOMETRIA-2 igual à de antes (2 de 34 faixas). Placar da EST-OP-LAJES-C50 com 0 linhas fora, linha a linha igual ao da main.

Fica para depois: a linha em y junto das vigas V3 e V4 tem 11,9 cm de largura no TQS (0,68 cm²) e no Estructo segue como nervura em T (1,26 cm², a favor da segurança).

Revisão independente: reprovou a primeira versão, que juntava as nervuras também com furo, capitel em cruz e pilar girado, sem leitura do TQS (aço até 21 % menor). Corrigido,
com um teste para cada caso.

Testes: `tests/test_laje_nervurada_capitel_uma_faixa_d4411.py`, com os momentos e o aço do FAP.

Obras já processadas: processe de novo as que têm laje nervurada lisa com capitel.
