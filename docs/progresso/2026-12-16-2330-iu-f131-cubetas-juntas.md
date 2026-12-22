## 16/12/2026 — IU.F131: cubetas de cada laje pintadas juntas

Frente do modelador (metas avançadas: 60 FPS no zoom e no pan). Na repintura da planta o Qt percorre item por item, e no
LAZER da OBRA-7 as 3.284 cubetas são ~6.500 itens (a figura e a face tracejada de cada uma); o custo era o percurso, não
o traço.

**O que mudou:** `estructo_ui/planta/cubetas_juntas.py`. Numa laje em que todas as cubetas têm a mesma caneta (cor
opaca, a face tracejada da mesma cor) e o pincel transparente, um item só por laje (`CubetasJuntas`) pinta o contorno de
todas e as faces, em blocos de ~32 cubetas vizinhas (uma região pequena da tela pinta só os blocos dela). As cubetas
continuam na cena com os dados, o estilo e a forma do clique de sempre: o item da figura fica com `ItemHasNoContents`
(o clique, a caixa de seleção, o brilho e a cópia do Mover seguem nele) e a face fica escondida. O desenho anota cada
cubeta desenhada, a `CenaPlanta` anota a que sai (`removeItem`, `clear`), o estilo e os comandos com a tela parada
(esconder, deslocar) marcam a laje, e `em_dia` refaz só as marcadas no fim do estilo da seleção; o estilo que só troca
as canetas (zoom novo, esquema) atualiza o item da laje sem refazê-lo. Cubeta escolhida, escondida ou deslocada solta a
laje (cada cubeta se pinta sozinha, como antes). Na plotagem (fôrmas e DXF), com a placa de vídeo (protótipo) e com a
caneta da cubeta mais larga que 1 px no esquema, nada se junta. O item da laje fica fora da `caixa_do_desenho` (achado
do revisor: a caixa dele soma a caneta cosmética em metros e mudava o lugar do corte completo).

**Pixels iguais:** o caminho único traça os mesmos segmentos com a mesma caneta (o tracejado recomeça em cada
`moveTo`); a ordem entre o contorno de uma cubeta e a face da vizinha muda, mas são da mesma cor, e a mistura de uma cor
sobre ela mesma só depende da ordem no arredondamento, quando as duas linhas tocam o mesmo pixel. Por isso a laje só se
junta com o zoom em que a menor folga entre cubetas (`menor_folga`, pelas caixas) dá 2,2 px ou mais
(`ESTRUCTO_CUBETAS_PIXELS`); mais longe ela se solta no próprio zoom (`_aplicar_escala` → `na_escala`) e, numa pintura
em escala menor que a da vista (miniatura), o item pinta cubeta a cubeta na ordem da planta. Prova:
`tools/bench/cubetas_juntas.py` (novo), todos os pavimentos de OBRA-2, OBRA-3 e OBRA-7 iguais à main (tela inteira, dois
pedaços, zoom 4× e 0,1×, com 1/7 das cubetas e 5 lajes escolhidas e sem seleção); `tests/test_cubetas_juntas_iu_f131.py`
(pixels × a mesma vista com cada cubeta sozinha, no enquadramento, de perto, de longe e na miniatura; seleção, comandos
e desfazer na 1ª e na 2ª etapa, no modelo sem cortes; cubeta deslocada com a tela parada; lugar na pilha; caneta larga;
clique; plotagem; cópia do Mover; `menor_folga` × conta por extenso). Mutações pegas: sem soltar a laje nos itens
escondidos ou deslocados, sem o lugar na pilha.

**Tempos** (repintura inteira fora da tela, CPU, 1600 × 900, `cubetas_juntas.py`): LAZER 29,9 → 23,6, GARAGEM 21,0 →
13,7, TÉRREO 23,0 → 18,6 ms. Na janela do programa (1600 × 900 com a fita e os painéis, escala ~14 px/m no LAZER) as
nervuras ficam a ~1,9 px: com os pixels iguais a laje fica solta e os tempos são os da main (`medir_modelador`, LAZER,
A/B 2 rodadas, n = 20). Juntando em qualquer zoom (`ESTRUCTO_CUBETAS_PIXELS=0`, mesmo A/B): pintura da planta inteira
38,8/37,8 → 30,5/27,8, pintura do zoom 19,3/17,9 → 14,0/13,4, do pan 14,7/15,6 → 13,0/13,0, da seleção 7,8/7,3 →
6,3/5,9 ms; comandos iguais. O preço: 0–238 pixels de 1 tom (de 255) diferentes no enquadramento e até 2 tons em
~0,4–10 mil pixels com o zoom mais longe (OBRA-7, 9 pavimentos com cubetas, `cubetas_juntas.py`): cartão ao Rodrigo.

Pendências (fila): o cartão do zoom longe; refs do snap no 1º movimento 8–16 ms; o resto do apagar com o 3D à vista.
