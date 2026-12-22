## 12/12/2026 — IU.F62 (M2b): uma cena guardada por pavimento na planta do modelador

Frente «Modelador sem travar» (meta do Eng. Rodrigo: trocar de pavimento e mover viga/pilar/laje abaixo de 100 ms).
Item M2b do 2º diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12, parte A.2), com as regras de aceite do plano
diretor de desempenho (séries repetidas com P50/P95, quadro na tela e bloqueio depois medidos à parte, orçamento de
memória em bytes, nenhuma cena velha depois de edição ou desfazer).

## O que mudou

- `estructo_ui/planta/cenas.py` (novo, `CenasGuardadasMixin` da `VistaPlanta`): ao trocar de pavimento, a cena do Qt
  do pavimento que sai fica guardada com o estado que o desenho preenche na vista (figuras, itens por elemento,
  títulos, partes do redesenho MS.2, lista conferida por um diff de `vars(vista)` na OBRA-7). Na volta:
  - nada mudou (mesma geração da vista, mesmo contexto de desenho, mesmo zoom de quando saiu): a cena entra como
    estava; só o transitório é refeito (avulsos, seleção, marcadores da consistência, linhas temporárias, itens fixos,
    prévia da IA, estilo da seleção pela diferença, grip). Canetas que dependem do zoom acertadas como no MS.2;
  - o modelo ou o contexto mudou: a cena guardada entra e o redesenho por partes do MS.2 refaz só as figuras que
    mudaram (o mesmo desenho do zero, já conferido no MS.2);
  - sem cena guardada: cena nova, desenho inteiro.
- Geração da vista (`invalidar_cenas`): sobe em toda diferença aplicada (`aplicar`), em todo `redesenhar` pedido de fora
  (critérios, propriedades, estilos, cargas) e no `carregar`; a troca de pavimento usa `_redesenhar_sem_invalidar`.
  Conservadora: qualquer mudança manda todas as cenas guardadas para o caminho por partes.
- Orçamento: `ORCAMENTO_CENAS_MB` = 320 (variável `ESTRUCTO_ORCAMENTO_CENAS_MB`), estimado por itens da cena ×
  12 kB (calibrado pela memória do processo na OBRA-7); passou, sai a usada há mais tempo. Outro edifício larga todas.
- Só a planta de trabalho do modelador guarda (`guardar_cenas`, ligado no navegador); miniaturas, folhas e
  exportação seguem como antes.
- Posição da vista na troca pelas barras de rolagem (pixels), como a troca de sempre; o `centerOn` arredondava meio
  pixel.
- `estructo_ui/coleta_lixo.py`: a coleta do temporizador espera o mouse parar (cursor parado e sem botão desde a volta
  anterior), até 20 s ou 1,5 milhão de objetos novos. Era o tranco depois da 1ª visita: a coleta das centenas de milhares
  de objetos do desenho caía inteira logo depois da troca (gerações 0/1 de 0,23 a 0,7 s; 0,63 s na 05-GARAGEM).
- Testes novos: `tests/test_cena_por_pavimento_m2b.py` (trocas, comando, desfazer, seleção e zoom contra a planta
  desenhada do zero item a item; marcadores e temporárias; orçamento; vista sem guarda e outro edifício) e um teste do
  adiamento em `tests/test_coleta_lixo.py`.

## Medidas (OBRA-7, janela real no xvfb, só planta; main dff347c + #1495 + #1497)

Roteiro `privado/DESEMPENHO/m2b/troca.py`: 1ª visita dos 13 pavimentos e 3 séries de revisitas embaralhadas (42 trocas),
com o mouse andando. «Quadro» = tempo síncrono da troca + um `repaint` da planta.

| Revisitas (42) | Antes P50 / P95 / máx | Depois P50 / P95 / máx |
|---|---|---|
| Troca síncrona | 155 / 476 / 652 ms | 7 / 11 / 14 ms |
| Até o quadro na tela | 226 / 633 / 827 ms | 33 / 75 / 88 ms |
| Maior bloqueio em 1,5 s depois | 37 / 105 / 118 ms | 29 / 75 / 95 ms (pintura que o Qt pede de novo) |

- 1ª visita: igual (sem cena guardada, desenho inteiro; P50 do quadro 250 → 219 ms, ruído). O maior bloqueio depois da
  1ª visita: P95 276 → 189 ms, máx 568 → 233 ms nesta série; a coleta adiada sai quando a mão para (ou no limite de 20 s com o mouse
  andando sem parar, ~0,3 s).
- Memória: 1.663 → 1.913 MB com as 13 cenas guardadas (+250 MB; estimativa do orçamento 254 MB).

## Revisão

Revisor independente: reprovado na 1ª rodada com 2 correções, feitas: `caixa_cortes` entrou no estado guardado (o
enquadrar cortava o corte completo na volta) e a cena atual que não fica guardada (isolamento, ocultos, plotagem) é
largada com os itens fixos tirados dela. O teste passou a comparar todo o estado guardado, a caixa total e a da cena, e
ganhou os casos do corte completo e do isolamento. Nota: o lugar do corte completo abaixo da planta já depende do
desenho anterior (a planta desenhada do zero o põe noutro x); na volta a cena fica como estava na tela.

## Pendências

- 1ª visita continua 100–600 ms (recriar os itens): pré-aquecer pavimentos com a tela parada e interrompível (regra 4
  do plano diretor), M2c canetas guardadas, M2d cubetas num item só por laje.
- A pintura de um quadro (25–70 ms, até ~100 na 06-LAZER) é da frente M1 (camada transitória, imagem guardada, planta na
  placa de vídeo).
- Geração por pavimento (hoje qualquer mudança invalida todas as cenas para o caminho rápido) só se a medida pedir.
