## 22/12/2026 — VE.31: deslocamentos no núcleo e medida do VE.29 ao VE.31 no notebook

**Item:** VE.31 (docs/roadmap/40-ve.md), thread «Medir o visualizador de esforços no notebook (4)».

**Diagnóstico.** No notebook, o VE.29 e o VE.30 já deixavam My abaixo de 50 ms, mas «D» na 06-LAZER ficava em 59 ms: as
envoltórias somavam todas as combinações a cada troca e o módulo e a direção passavam por uma dezena de vetores do numpy.

**O que mudou.** `soma_deslocamentos`, `modulo_direcao` e `pontos_deformada` no núcleo, com as contas de antes na mesma
ordem. A combinação que vale em cada estação da envoltória não muda: fica guardada (um byte por estação).

**Prova.** Contra o Python estação a estação (`sum()`, `math.sqrt`), com NaN, infinito, zeros e números extremos; a cena e os
atores contra o caminho em numpy; 69 combinações, envoltórias e casos da OBRA-7 iguais byte a byte.

**Medida (notebook, OBRA-7, P50 de 30, troca + 1º quadro; roteiro `tools/bench/ab_dados_na_placa.py` com `ALVO=rotulos`).**

| Pavimento | Grandeza | Rótulos do VTK | VE.29 e VE.30 | VE.31 |
|---|---|---|---|---|
| 06-LAZER | My | 61 a 74 | 42 | 49 |
| 04-TÉRREO | My | 45 a 55 | 30 | 35 |
| 06-LAZER | D | 77 | 59 | 38 |
| 04-TÉRREO | D | 46 | 34 | 28 |

O VE.31 não mexe em My: a diferença entre as duas rodadas é a carga do computador (a coluna dos rótulos do VTK, medida junto,
sobe na mesma proporção). A 06-LAZER em My fica no limite da meta quando o computador está ocupado (máximo de 61 ms).

**Pendências.** Nenhuma na meta de 50 ms. A legenda de cores custa ~3 a 5 ms do 1º quadro, se um dia for preciso.
