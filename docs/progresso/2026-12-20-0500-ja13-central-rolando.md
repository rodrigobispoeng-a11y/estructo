## 20/12/2026 — JA.13: rolar a Central de critérios sem travar

Depois do JA.11, rolar até o fim ainda travava: na nuvem (OBRA-7, xvfb, `tools/bench/medir_cartoes_central.py`)
até ~0,25 s por volta; no notebook (janela real) perto de 1 s. Medido à parte (`JanelaCriterios` sozinha, xvfb):
com os 680 critérios montados, inserir um cartão vazio custava 81 ms; com a quebra de linha desligada nos nomes, 2 ms.
O QLabel com quebra refaz o `QTextLayout` a cada `heightForWidth`, e o layout do painel pergunta a altura de todas
as linhas a cada cartão que entra. O resto era o cartão grande (até ~100 linhas) montado numa volta só (~150 ms).

- `RotuloQuebrado` (nome do critério): QLabel com quebra que guarda a altura de cada largura; apaga a memória quando
  o texto, a fonte ou o estilo mudam. Inserir um cartão com tudo montado: 81 → 10 ms.
- `PainelCartoes._montar_parte`: o cartão nasce com o título e a contagem inteira e recebe as linhas em partes de
  10 por volta (`LINHAS_POR_VOLTA`); ler `linhas` continua montando tudo.

Telas iguais pixel a pixel à main (Central com todos os cartões, no alto, a 1/3, a 2/3, no fim e estreitada).
Medidas (OBRA-7, nuvem, rolando uma página a cada 80 ms até o fim): maior travada 245 → ~100 ms; o maior trecho
dentro do `_continuar` 150 → 20–30 ms. Notebook: remedir.
Testes: `test_criterios_cartoes_ja13.py` (novo) e os 98 dos critérios.
