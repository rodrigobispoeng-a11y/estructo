## 16/12/2026 — VE.12: troca de combinação mais barata nas plantas grandes (cores e hachuras)

Pedido do Eng. Rodrigo (16/12, 12h06 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

Na 06-LAZER da OBRA-7 (16,6 mil barras, 88 mil estações, 282 mil hachuras) a troca de combinação ainda gastava ~170 ms
de CPU antes do quadro: as cores TQS de 350 mil valores (estações e hachuras) eram ~40 % dos atores, com duas passadas
(barras e lajes) e atribuições por máscara na matriz n × 3; o resto era leitura das hachuras por índice com vetor,
cópias para o VTK, a cor pelo sinal feita sempre, e na cena os nós, trechos e bases refeitos a cada troca e um
`__init__` de dataclass congelada por diagrama.

O que mudou:
- `ve.cores_tqs`: barras e lajes numa passada (o segmento da laje sai da contagem das âncoras: o das barras mais 1 se
  a âncora do zero < x, o mesmo do `searchsorted` na escala da laje); as grandezas de cada segmento numa tabela lida
  por `take`; as pontas (abaixo da 1ª âncora, acima da última, NaN) como linhas da tabela com f = 0. Mesmas contas
  em cada valor. 350 mil valores: ~60 → ~15 ms.
- `atores_diagramas`: hachuras e topo lidos por `take`; a linha do diagrama sem as cópias pela máscara quando não há
  deslocado; os vetores novos vão ao VTK sem cópia (`deep=False`, o VTK guarda a referência); a cor pelo sinal só no
  modo sem cores.
- `ve.cena`: nós por id, trechos e bases guardados com a estrutura no avaliador; `_diagrama` monta o `Diagrama3D`
  sem o `__init__` da dataclass congelada (mesmos campos, igualdade e hash).
- Janela: o conjunto das barras ocultas só quando há ocultos; a diagonal da escala uma vez por modelo.

Medida (nuvem, OpenGL por software; OBRA-7; `tools/bench/medir_visualizador_esforcos.py`, CPU do gesto sem o
quadro; main 0c4c1d0 × ramo, mesmo container):

| CPU P50 | antes | depois |
|---|---|---|
| Trocar combinação, 06-LAZER | 169 ms | ~110 ms |
| Trocar combinação, 04-TÉRREO | 56 ms | 49 ms |
| Trocar combinação, pórtico | 88 ms | 49 ms |
| Trocar grandeza, 06-LAZER | 169 ms | 112 ms |
| Atores dos diagramas, 06-LAZER (`atores_diagramas`) | 121 ms | 58 ms |

O quadro do OpenGL por software (~120 ms na 06-LAZER) fica no tempo da nuvem; no notebook é a placa.

Igualdade: `tools/bench/igual_diagramas.py` na OBRA-7 (360 casos: pontos, células, valores, cores e opacidade de cada
ator, hachuras incluídas, e os valores da cena), main × ramo: iguais. Testes novos: `cores_tqs` × `cor_tqs` valor a
valor fora da legenda (±inf, NaN, âncoras) e com a âncora do zero numa âncora, abaixo da 1ª e acima da última.

Pendente: coletas parciais de 70–200 ms logo depois de abrir (VE.13); a parte do quadro precisa de medida na placa do
notebook.
