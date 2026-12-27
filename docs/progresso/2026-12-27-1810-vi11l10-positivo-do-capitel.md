## 27/12/2026 — VI.11l10: positivo do capitel da laje nervurada como o TQS

- O comparador com o TQS passou a ler o positivo do capitel da nervurada, que ficava sem par. Ele só faz par com faixa maciça do TQS; o das nervuras continua por nervura.
- A comparação mostrou a mínima acima da do TQS em C50: 6,24 cm²/m contra 5,49 (x) e 5,71 (y). O TQS usa o As do Md,mín com piso de 0,15 %, e não a taxa da Tabela 17.3 (D-4410).
- A mesma regra vale nas faixas maciças da obra (laje lisa e capitel dela) e foi adotada nelas, dentro do critério `lajes_minima_md_min_tqs`, já ligado.

Placar da EST-OP-LAJES-C50, processada inteira no Modelo VI: 0 linhas fora, como antes, e o positivo do capitel com par: 5,50 × 5,49 em x e 5,72 × 5,71 em y. Faixa a faixa, as dez
do capitel ficam a até 2 % do TQS (`tools/bench/positivo_faixas_tqs.py`, com a opção nova `--c50`). Em C30 nada mudou no positivo do Piso 1: EST-OP-LAJES com 0 de 46 faixas fora de
2 % e EST-OP-GEOMETRIA-2 com 2 de 34, iguais à main.

Fica para depois: na mesma Cobertura, as nervuras em x fora do capitel pedem 2,99 cm² por nervura e o TQS 2,40 (+25 %, a favor da segurança); em y, 1,89 × 1,82.

Revisão independente: reprovou por um ponto, corrigido (a faixa junto da viga em que as barras não cabem perdia o As do Md,mín). O negativo de borda das maciças entrou na mesma regra.

Testes: `tests/test_laje_minima_c50_d4410.py`, com o As do Md,mín à mão e os valores das faixas do TQS.

Obras já processadas: processe de novo as que têm laje maciça ou nervurada com fck acima de 30 MPa. A mínima diminui; até o C30 as maciças não mudam.
