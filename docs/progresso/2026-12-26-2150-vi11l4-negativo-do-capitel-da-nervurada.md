## 26/12/2026 — VI.11l4: negativo do capitel da laje nervurada como o TQS

- O comparador com o TQS passou a ler o negativo do capitel da nervurada. Antes só via o das bordas.
- A comparação mostrou falta de aço: o Estructo armava o capitel pelo momento médio na largura dele, e o TQS arma pelo pico de cada linha da grelha. No P6 da EST-OP-LAJES-C50, 10,1 e
  9,7 cm²/m contra 15,82 e 24,28 do TQS.
- O capitel se arma agora em faixas, pelo pico de cada linha (D-4330). No P6: 15,91 e 24,21 cm²/m. Critério `lajes_nervurada_capitel_faixas_tqs`, ligado.
- A planta de armadura negativa mostra as faixas, a memória lista cada uma e o relatório de lajes também. O nome do pilar se desloca quando a barra de uma faixa estreita passa por ele.
- O relatório de lajes não trazia o negativo da faixa maciça com vários pilares na borda livre; agora traz.

Placar: EST-OP-LAJES-C50 de 2 para 0 fora; EST-OP-LAJES e EST-OP-GEOMETRIA sem nenhuma linha mudada.

Testes: `tests/test_laje_nervurada_capitel_faixas_d4330.py`, com o aço, a tira e a junção de faixas à mão. Os oráculos escritos com o momento médio rodam com o critério desligado, sem alteração.

Revisão independente: reprovou por dois pontos, corrigidos (negativo fora do relatório de lajes; m− da faixa que não era o pico quando a armadura mínima governa).

Obras já processadas: processe de novo as que têm laje nervurada sem viga com capitel maciço. A punção desses pilares também muda, porque a taxa de armadura lê as barras do capitel.

AGUARDA VALIDAÇÃO: planta de armadura negativa do capitel (visual).

VALIDADO por Eng. Rodrigo em 27/12/2026: planta aprovada.
