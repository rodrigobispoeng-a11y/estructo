## 15/12/2026 — IU.F115: selecionar com um clique ≤ 50 ms

Continuação do IU.F114 (Eng. Rodrigo, 14/12/2026 e 15/12/2026: comandos ≤ 50 ms). Medido fase a fase com o roteiro
novo `tools/bench/medir_selecao.py` (o mouse chega ao elemento, espera, e o clique vem depois, como a mão; corta no fim
da 1ª pintura da planta), o clique gastava ~20 ms ao soltar (painel de propriedades 4–10, aba do ribbon 3, árvore,
tabelas), 10–25 ms ao apertar (os itens do pixel pedidos três vezes à cena, 3–5 ms cada) e o trecho realçado refazia
os apoios da viga duas vezes. Agora:

- O clique na planta (`VistaPlanta.soltar_caixa` marca `_clique_de_selecao`) põe a seleção nos comandos
  (`_selecao_3d`) e nas plantas (realce, grips) na hora; a árvore, a aba, o painel, as tabelas e as vistas 3D vêm logo
  depois do quadro (`canvas.depois_de_pintar`, e em 200 ms sem quadro), pelo caminho de sempre. Outra seleção antes do
  quadro vence. Seleção pelo 3D, pela árvore ou pelo programa: na hora. `ESTRUCTO_SELECAO_DEPOIS_DO_QUADRO=0` desliga
  (os testes rodam desligados, como o IU.F105).
- `_Canvas.items(x, y)` com memória dentro de `uma_consulta_por_pixel()` (o clique e o brilho do movimento).
- `poligono_do_trecho` usa os vãos guardados da planta (`extremos_do_vao`/`secao_do_vao` aceitam `vaos`).
- `depois_de_pintar` pede o quadro no pixel do mouse (`pixel_do_mouse`), não em (0, 0): o QGraphicsView junta os
  itens da caixa que envolve a região pedida, e o canto somado ao elemento clicado dobrava a pintura (TÉRREO, viga do
  meio: região 43×260 px virava 588×529, pintura 12 → 27 ms). Vale também para os comandos em duas etapas (IU.F105).

Medida (nuvem, OBRA-7, main × ramo alternados, duas rodadas, 12 cliques, 1º quadro P50 em ms):

| Pavimento | Alvo | main | IU.F115 |
|---|---|---|---|
| TÉRREO | viga do meio | 82 / 75 | 51 / 62 |
| TÉRREO | viga mais longa | 46 / 37 | 27 / 26 |
| TÉRREO | pilar | 39 / 46 | 23 / 22 |
| LAZER | viga do meio | 44 / 44 | 29 / 26 |
| LAZER | viga mais longa | 39 / 38 | 27 / 19 |
| LAZER | pilar | 38 / 34 | 21 / 16 |

A viga do meio do TÉRREO oscila muito nas duas versões (cliques de 20 a 500 ms; numa 3ª rodada do ramo, 42 ms):
o apertar ainda consulta a cena (cadeado ~6 ms, itens do pixel ~6 ms) e a pintura varia de 8 a 165 ms na mesma região.

Teste: `tests/test_selecao_depois_do_quadro_iu_f115.py` (oráculo: o caminho de sempre, com tudo na hora; outra
seleção antes do quadro fica; 3D na hora; uma consulta por pixel; os vãos dados dão o mesmo polígono; o pixel do
quadro).

Pendências (seção B do HANDOFF): viga do meio do TÉRREO (cadeado e itens do pixel no apertar); 2ª etapa no LAZER;
refs do snap no 1º movimento depois do comando.
