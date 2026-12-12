# ADR-0018 — Planta do modelador desenhada pela placa de vídeo (OpenGL 3.3, cena guardada)

Estado: Aceito em 12/12/2026 pelo Eng. Rodrigo («Aceitar, ligar só depois»: protótipo entra desligado; ligar por padrão depois dos itens 3 da escolha) | Data: 12/12/2026 | Item: M1c do 2º diagnóstico de desempenho (D-2130)

## Contexto

Pedido do Eng. Rodrigo (12/12/2026 20h44 UTC): trocar de pavimento e mover viga, pilar ou laje no modelador abaixo de
100 ms, sempre. No 2º diagnóstico (RANKING-DESEMPENHO-2026-12-12, item M1c), a planta da OBRA-7 tem 6 a 9 mil itens
do `QGraphicsScene` por pavimento e o Qt repinta todos a cada quadro (20 a 80 ms só de pintura num i7, mais na
nuvem). O banco de testes no notebook (RTX 3070) mostrou que o QPainter sobre OpenGL não ganha nada (20–26 ms, igual
ao raster) e que uma cena guardada na placa desenha em 0,31–0,35 ms. Decisão D-2130 (cartão, 21h24 UTC): «Sim,
protótipo no modelador com ADR». O plano diretor de desempenho (aceito às 21h42 UTC) pediu que o protótipo cobrisse
o desenho CAD completo e que o ganho fosse medido sobre a imagem guardada (M1a), não sobre o desenho de hoje.

## Alternativas consideradas

1. **Seguir só com o Qt e cortar trabalho** (M1a imagem guardada, M2b cena por pavimento, M3 figuras só do que mudou):
   necessário de qualquer jeito, mas o quadro inteiro continua proporcional ao número de itens (zoom e arrasto).
2. **QPainter sobre `QOpenGLWidget`** (o Qt desenha pela placa): medido, não ganha (o QPainter continua item a item).
3. **Cena guardada na placa (escolhida)**: os traços e preenchimentos de todos os itens ficam em buffers na placa; o
   quadro é uma transformação e três chamadas de desenho. A cena do Qt continua sendo o modelo da tela (seleção,
   clique, snap, impressão), a placa só desenha.
4. Motor 2D de terceiros (Skia, ThorVG, NanoVG): dependência nova, licença a conferir, e não guarda a cena do jeito
   que precisamos; não traz nada que o protótipo não fez.
5. Vulkan, Direct3D 11/12: só Windows já resolve com OpenGL 3.3 (todo driver de 2012 para cá); troca de API não é o
   gargalo (diagnóstico: baixo retorno agora).

## Evidências (protótipo, branch `claude/project-thread-2rzjwe`)

Arquivos: `estructo_ui/desenho2d/placa_tracos.py` (itens → registros), `estructo_ui/desenho2d/placa.py` (cena na
placa, atualização, desenhador, pintor), ligação na `CanvasDesenho2D.paintEvent` e na `CenaPlanta`; desligado por
padrão (`ESTRUCTO_PLANTA_PLACA=1` liga). Medidor: `tools/medir_planta_placa.py`.

O que o protótipo cobre:

- **Traços** como instâncias de quadriláteros (6 vértices, `gl_VertexID`), caneta cosmética (pixels) ou na escala da
  cena, pontas retas ou quadradas; **tracejado** pelo padrão da caneta (até 8 valores) com a fase contada ao longo do
  caminho (a distância acumulada vai em cada segmento); curvas (Bézier do `QPainterPath`) em 12 passos por trecho.
- **Preenchimentos** triangulados uma vez (`shapely.constrained_delaunay_triangles`, GEOS; shapely já é dependência),
  regra par-ímpar com os furos; **hachuras** do Qt (horizontal, vertical, cruz, diagonais, 8 px na tela como o Qt) e
  densos (Dense1–7 como transparência); **transparência** (preenchimentos translúcidos num passo próprio sem gravar
  profundidade); **textos Romans** pelos traços da própria fonte (`TextoCad`).
- **Ordem de desenho** do Qt como profundidade (posição de cada item na ordem de empilhamento → `z`), com MSAA 4×.
- **Precisão**: coordenadas em float32 relativas ao centro da cena; a translação entra na matriz do quadro em
  double, então a 100 km da origem o erro continua abaixo de 1 mm.
- **Camada transitória fica com o Qt**: prévia, faixa, brilho, grips, caixa de seleção, marcador do snap, linha de
  erro, leitura e itens que ignoram a escala são pintados pelo QPainter por cima do desenho da placa, sem entrar nos
  buffers (`placa_tracos.DADOS_TRANSITORIOS`).
- **Troca de pavimento sem travar**: a cena nova é montada em fatias de 1.200 itens no tempo ocioso; enquanto monta,
  o Qt pinta como hoje.
- **Comando atualiza só o que mudou** (ver Achados); oráculo no teste: depois de cada comando, os registros e a ordem
  de empilhamento na placa são iguais aos de uma montagem inteira nova da mesma cena.
- **Sem OpenGL 3.3** (área de trabalho remota, máquina virtual, driver antigo) a planta não liga a placa e segue com o
  Qt; erro da placa num quadro → o Qt volta a desenhar e não sai mais. **Perda de contexto** (janela levada a outra
  tela, driver reiniciado): o desenhador solta tudo e reenvia os buffers no quadro seguinte.
- **Medidas sem `glFinish`** no caminho normal: tempo da placa por consulta de tempo (`QOpenGLTimerQuery`), lido no
  quadro seguinte; bytes enviados e chamadas de desenho por quadro. `ESTRUCTO_PLACA_MEDIR=1` põe o `glFinish` só para
  o medidor.
- **Impressão e exportação** não mudam: usam `QGraphicsScene.render` (Qt), independentes da tela.

Medidas na nuvem (sem placa: llvmpipe, OpenGL por software; servem para conferir o desenho e a CPU, não a placa):

| OBRA-7, 3 pavimentos | Qt hoje | Placa (software) |
|---|---|---|
| montar a cena na placa (fatias de até 48 ms, o Qt pinta enquanto isso) | — | 43–136 ms |
| atualizar a placa depois de mover pilar (836–1038 itens refeitos pela planta) | — | 87–125 ms |
| mesmo, no 12-RESERVATÓRIO (322 itens) | — | 35 ms |
| tempo da placa por quadro (consulta de tempo, llvmpipe) | — | 0,6–14 ms |
| capturas: pixels com diferença > 48 (de 255) | — | 1,2–3,4 % (bordas do antisserrilhado) |

Capturas lado a lado (Qt | placa | diferença), de longe e de perto, anexadas no PR. As diferenças são de
antisserrilhado (MSAA × antisserrilhado do QPainter, meio pixel nas bordas) e hachura densa de pilar em zoom muito
distante (linhas de 1 px a 1,5 px umas das outras ficam cheias na placa).

### Notebook do escritório (i7-11800H, RTX 3070 Laptop, driver 621.47, OpenGL 4.6), 12/12/2026

OBRA-7 importada da pasta do TQS no notebook (sem processar), 3 pavimentos maiores, `tools/medir_planta_placa.py`
com vsync desligado (formato padrão com `swapInterval 0`; com vsync tudo fica preso em 16,7 ms). P50 da 4ª rodada
(a 3ª dá o mesmo):

| Medida (P50, ms) | 04-TÉRREO (6.174 itens) Qt / placa | 06-LAZER (9.008) Qt / placa | 05-GARAGEM (8.141) Qt / placa |
|---|---|---|---|
| Quadro inteiro | 81 / 3,7 | 103 / 4,4 | 78 / 4,3 |
| Zoom: passo + quadro | 61 / 6,1 | 82 / 4,6 | 64 / 5,7 |
| Arrasto: passo + quadro | 78 / 4,3 | 108 / 5,8 | 86 / 6,2 |
| Passar o mouse, 10 movimentos com quadro | 940 / 49 | 1.711 / 59 | 1.439 / 54 |
| Tempo da placa | — / 3,1 CPU + 0,6 GPU | — / 3,4 + 1,2 | — / 4,0 + 0,9 |
| Mover pilar: comando | 1.239 / 1.215 | 440 / 461 | 367 / 351 |
| Mover pilar: eventos + 1º quadro (P95) | 290 (312) / 248 (546) | 263 (285) / 213 (563) | 231 (273) / 154 (553) |
| Ctrl+Z com quadro | 1.442 / 1.352 | 637 / 605 | 512 / 398 |
| Trocar pavimento: comando | — | 2.584 / 2.624 | 2.027 / 2.240 |

- O quadro pela placa fica **15 a 25× mais rápido** (zoom e arrasto 10 a 19×). A GPU gasta 0,6–1,2 ms; o resto é a
  CPU (camada transitória, itens sobrepostos, chamada nativa).
- Comandos e troca de pavimento **não mudam**: o tempo está no modelo e na planta, não no desenho. A placa refaz
  572–1.106 itens por pilar movido (83–145 ms), porque a planta recria esses itens; o P95 do 1º quadro (≈ 0,55 s) é
  a 1ª edição depois de selecionar, em que a planta refaz ~4 mil itens e a placa remonta em fatias (antes da correção
  de f904a6c essa explicação região a região travava 6–25 s).
- Capturas: 1,5–3,7 % dos pixels diferem mais que 48 de 255 (antisserrilhado e hachura densa); nada visível.
- Intel UHD: não deu para forçar sem mudar a configuração gráfica do Windows; fica para uma rodada com o ok do
  Eng. Rodrigo.
- Ganho sobre a M1a: a imagem guardada da M1a deve resolver o passar o mouse e a seleção (a imagem não muda), mas zoom,
  arrasto e toda edição redesenham a cena inteira (61–108 ms no Qt). Nesses a placa leva 4–6 ms.

## Achados (valem fora da placa)

1. **O Qt troca as regiões por «mudou tudo»** quando alguém está ligado ao `QGraphicsScene.changed` e (a) um item sai
   da cena (`QGraphicsScenePrivate::markDirty`, ramo de compatibilidade do Qt 4.4) ou (b) um item com caixa nula
   (caminho vazio: prévias vazias, cargas sem área) muda de geometria (`QGraphicsItem::prepareGeometryChange`). Na
   planta isso acontecia em todo comando. Solução: a `CenaPlanta` liga o aviso só enquanto o Qt processa os itens
   sujos e emite as regiões (eventos `MetaCall` da própria cena); itens postos e tirados chegam pela `CenaPlanta`.
2. **`QGraphicsScene.items(região)` chama a caixa de cada item perto, em Python** (`_ItemFigura.boundingRect`,
   `TextoCad.boundingRect`): centenas de consultas pequenas custavam 1–2 s. As regiões são explicadas pelas caixas
   guardadas e pelos itens postos agora; só a região que nenhum explica vai à consulta exata.
3. **O Qt muda a ordem de itens que não mudaram** (item tirado e reposto, `stackBefore`): pôr os novos entre os
   vizinhos errava; a ordem sai de novo do Qt (consulta sem região, que só ordena) quando há item novo.
4. **Cada comando da planta refaz ~1.000 itens na OBRA-7** (camada de cargas inteira, eixos, títulos): é o que domina o
   tempo da atualização da placa e também o do Qt. Cortar isso é o M3 (figuras só do que mudou), pré-requisito do
   alvo de 100 ms com ou sem placa.

## Restrições

Licença proprietária (uso comercial fechado): nenhuma dependência nova (PySide6 QtOpenGL, numpy e shapely já estão).
Windows 11, OpenGL 3.3 perfil de compatibilidade. Notebook do escritório com RTX 3070; outras máquinas com Intel UHD.

## Escolha proposta

1. Adotar a cena guardada na placa para a planta do modelador, ligada por padrão onde houver OpenGL 3.3, com o Qt como
   caminho de reserva automático e uma chave nas configurações para desligar.
2. A cena do Qt continua sendo a fonte da verdade da tela (seleção, clique, snap, impressão, exportação); a placa só
   desenha o que a cena tem. Nada de modelo paralelo.
3. Antes de ligar por padrão: rodada numa Intel UHD; integração com a M1a (a placa pinta também a camada transitória
   `canvas.camada`); e o M3, para o comando refazer dezenas de itens, não mil.
4. Próximos passos do desenho: buffers por pavimento e por faixa (enviar só a faixa mudada; hoje o buffer inteiro sobe
   quando muda, 4–5 MB na OBRA-7), DPI por tela, e as vistas de detalhe (`CanvasDesenho2D` de pilares, vigas, lajes)
   pelo mesmo caminho.

## Consequências

- Quadro inteiro (zoom, arrasto, passar o mouse) deixa de depender do número de itens (placa: 0,3 ms no banco do
  notebook); a CPU fica com a camada transitória e com a atualização da cena.
- O código da planta não muda para desenhar; muda o que avisa a placa (postos, tirados, ordem).
- Um segundo caminho de desenho para manter: o teste de oráculo (placa por partes = montagem inteira) e as capturas
  lado a lado entram na suíte e no medidor.
- Erro de driver vira «volta ao Qt», nunca tela preta.

## Condição de revisão

Reabrir se: no notebook o quadro pela placa não ficar ao menos 5× mais rápido que a imagem guardada da M1a no zoom e
no arrasto; numa Intel UHD aparecer diferença visível nas capturas; ou um driver do escritório não abrir o 3.3.
