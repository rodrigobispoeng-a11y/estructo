## 16/12/2026 — IU.F129: figuras da planta sem caixa em Python

Frente do modelador (metas avançadas: comando ≤ 50 ms com a trava depois). Base na main (pós #1741), LAZER da OBRA-7,
n = 12: totais já na meta (mover pilar 12, mover viga 31, grip 33, apagar 43 ms); «depois» 48–49 ms.

**Medida da pintura das cubetas** (repintura inteira da planta enquadrada do LAZER fora da tela, CPU, A/B intercalado
pintura a pintura, n = 60–120): com cubetas ~55 ms, sem as 3.284 cubetas ~28 ms. Das ~27 ms: o pincel transparente
não custa nada (igual sem pincel); as linhas tracejadas (filhas) ~1 ms; trocar as `_ItemFigura` por itens C++ iguais
(mesmo caminho, caneta, pincel e filhas) 55 → 44 ms, pixels iguais; juntar tudo num caminho só ~30 ms (o resto é o
custo C++ por item). Os ~10 ms eram a ida ao Python no `boundingRect`, que o Qt pede a cada item em cada pintura.

**O que mudou:** `_ItemFigura` sem `boundingRect`/`setPath` em Python. A caixa do QGraphicsPathItem fica guardada no
C++ e, com caneta, é a de `shape()` (os anéis com a seção de baixo do pilar); sem caneta (viga, laje e bordo só com
arestas), a do caminho, que nelas coincide com a dos anéis. Refeita pelo Qt quando muda o caminho ou a caneta. Caminho
que sai da caixa dos anéis (só por arredondamento nas obras, ~5e-7 m) põe na forma a diagonal da caixa unida, ida e volta,
sem área: a caixa fica a união, como antes, e o clique não muda (`setPath`, chamado só ao trocar o caminho). O pilar
que passa com variação de seção (a seção de baixo só na forma) fica em `_ItemFiguraAbaixo`, com a caixa em Python como
antes: sem caneta (estado «formas» com o contorno oculto) o Qt usaria só a caixa do caminho (achado do revisor).
`item_da_figura` escolhe a classe.

**Prova:** `tools/bench/caixas_figuras.py` (novo) em todos os pavimentos de OBRA-2, OBRA-3 e OBRA-7, na main e no ramo:
31.726 figuras na OBRA-7, caixas iguais à regra de antes (diferença máxima 0) e sha1 dos pixels iguais
(enquadrado, zoom 4× e com 400 figuras selecionadas). `tests/test_figura_caixa_iu_f129.py`: caixa = regra de antes
(caminho ∪ forma) com caneta do estilo, da seleção, sem caneta (NoPen e largura 0) e depois de trocar o caminho; clique na
seção de baixo do pilar com e sem caneta; caminho maior que os anéis. Mutação: sem a classe do pilar, 2 casos falham.

**Tempos** (LAZER, `medir_modelador`, A/B alternado × main, 2 rodadas, n = 15, P50 «depois»): mover viga 51/47 →
48/43, grip 48/55 → 41/45, apagar 59/54 → 47/47, mover pilar 43/33 → 39/42 (ruído) ms; totais mover viga 32/29 →
29/26, grip 32/37 → 28/35, apagar 52/48 → 43/44 ms.

Pendências (fila): o custo C++ por item das cubetas (~15 ms na repintura inteira; juntar as cubetas da laje num item
só pintado e manter as de clique muda seleção, exportação e plotagem: estudar), vizinhos com o 3D à vista ~19 ms,
refs do snap no 1º movimento 8–16 ms.
