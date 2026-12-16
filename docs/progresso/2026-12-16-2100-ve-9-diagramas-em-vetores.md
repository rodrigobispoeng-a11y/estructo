## 16/12/2026 — VE.9: diagramas do visualizador de esforços em vetores do domínio à tela (mesmo desenho)

Pedido do Eng. Rodrigo (16/12, 12h53 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

Na troca de combinação da grelha 06-LAZER da OBRA-7 (16 mil barras, 104 mil estações), a `cena` criava um
`PontoDiagrama` por estação e refazia a direção do desenho de cada barra; os atores tiravam de novo dos objetos as
bases, os valores e as direções, e refaziam índices, células e a base das hachuras, que só dependem das barras.

O que mudou:
- `ve.cena`: a cena traz os pontos em vetores (`Cena3D.vetores`: bases, valores, direções, deslocados, pontos por
  barra); os `PontoDiagrama` de cada diagrama só são feitos quando alguém os lê (tabela, clique, seleção), com os
  mesmos números (`_PontosEmVetor`, que se compara como a tupla de antes). Bases das estações e direção do desenho por
  barra guardadas no avaliador com a estrutura (`_Avaliador.geometria`). Máximo e mínimo pelo argmax/argmin (o
  primeiro no empate, como o `max`/`min` do Python; com NaN, o caminho de antes).
- `atores_diagramas`: lê os vetores da cena (cena montada à mão continua pelos pontos) e guarda, pelas barras, os
  índices, as células e a base das hachuras (`_estrutura_dos_diagramas`); as marcas dos valores só passam pelo Python
  nas barras que têm alguma.

Medida (nuvem, OpenGL por software; OBRA-7; base = VE.6):

| | antes | depois |
|---|---|---|
| CPU da troca de combinação, 06-LAZER (`redesenhar`) | 460 ms | 210 ms |
| Trocar combinação até o quadro, pórtico (P50) | 744 ms | 396 ms |
| idem 04-TÉRREO | 510 ms | 338 ms |
| idem 06-LAZER | 721 ms | 591 ms |
| Trocar combinação com o Modelo 3D, 06-LAZER | 881 ms | 661 ms |

O quadro do OpenGL por software (~170 ms na 06-LAZER) fica no tempo da nuvem; no notebook é bem menor.

Igualdade: `tools/bench/igual_diagramas.py` na OBRA-7 (360 casos: pontos, células, valores, cores e opacidade de cada
ator e os valores da cena), base × ramo: iguais. Testes do visualizador passam sem mudança (os da igualdade dos
diagramas do VE.1–VE.6 comparam contra o caminho de antes).

Pendente: o quadro de 2,3 s quando a cena física chega (VE.8b); a coleta de lixo depois de abrir; o item VE.8 do
roadmap fica `[ ]` até o VE.7 (#1736) entrar (mesmo trecho do arquivo): VE.8a e VE.8b o cobrem.
