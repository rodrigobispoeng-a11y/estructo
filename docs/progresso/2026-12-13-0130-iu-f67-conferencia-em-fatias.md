## 13/12/2026 — IU.F67 (M5): conferência adiada em fatias

Frente «Modelador sem travar» (meta do Eng. Rodrigo, 12/12: mover viga, pilar, laje e trocar de pavimento abaixo de
100 ms, sempre). Item M5 do 2º diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12). Empilhado no IU.F64/IU.F65
(PR #1506), que já pula o retrato logo depois da conferência (M6).

## O que mudou

- `estructo/modelo/__init__.py`: o corpo de `_validar` virou o gerador `_validar_em_passos`, com um `yield` por
  elemento (pilares, vigas, lajes, desenhos), por parte da planta (aberturas, fundações, cargas, RPUs) e por regra do
  edifício (relações, casos de carga, exceções, materiais, critérios, IDs). `_validar` só esgota o gerador: o código é
  um só e a lista sai a mesma, na mesma ordem.
- `estructo/modelo/comandos.py`: `_retrato_em_passos` (o mesmo `_retrato`, com um passo por objeto do 2º nível),
  `_contar_erros` (a contagem de `_erros` a partir da lista) e `Historico.validar_em_passos`: retrato em passos, depois
  a validação em passos; no fim guarda o mesmo que `validar_agora(logo_a_seguir=True)`. `marca_do_modelo` /
  `mudou_desde`: (`_mudancas`, `projeto.revisao`); conferência de um modelo que mudou no meio nunca é guardada.
- `estructo_ui/janela_principal.py`: `_conferir_agora` começa a conferência; `_continuar_conferencia` roda passos até
  `FATIA_CONFERENCIA_MS` (8 ms, ao menos um passo) dentro do mesmo `consistencia_planta.memorizado` e marca a fatia
  seguinte (`singleShot(0)`); se o modelo mudou, larga e marca outra conferência; `_terminar_conferencia` (lista de
  ocorrências, sem conferir o retrato de novo) e `_marcadores_da_conferencia` vêm cada um na sua vez. Pedido repetido
  com a mesma conferência em curso não recomeça.
- Hipótese conservadora (documentada em `validar_em_passos`): mudança do modelo fora do histórico e do
  `registrar_alteracao` (a regra do projeto proíbe) não é vista entre as fatias; o retrato tirado ANTES da validação
  não confere e o resultado é refeito na próxima vez que for pedido.
- Teste novo `tests/test_conferencia_em_fatias_m5.py` (10 casos): validação em passos = `validar` (com e sem
  documentos, marcas dos documentos), retrato em passos = `_retrato`, `Historico.validar_em_passos` = `validar_agora`,
  modelo mudado no meio não guarda; na janela: fatias de um passo dão a mesma lista de ocorrências, comando no meio
  larga a conferência e a seguinte confere o estado novo.

## Conferência

- `igual.py` (privado/DESEMPENHO/m5): lista de problemas, marcas e retrato em passos × inteiros em 4 obras (OBRA-7,
  edifício-modelo completo, Mod-Padrão, CT-D4), com e sem documentos: todos iguais. OBRA-7 sem documentos (o caminho
  da conferência): 3105 passos, maior 7,4 ms; retrato 1292 passos, maior 1,8 ms.
- 192 arquivos de teste que usam validação, histórico, `problemas` ou o estado do projeto: verdes.

## Medidas (OBRA-7, 04-TÉRREO, janela real no xvfb, 15 repetições, P50/P95 em ms, base = #1506)

«Depois» = maior bloqueio da tela nos 1,2 s seguintes ao comando (onde a conferência adiada caía num bloco só).

| comando | depois, só planta, antes | depois, só planta, depois | depois, com 3D, antes | depois, com 3D, depois |
|---|---|---|---|---|
| mover pilar | 66/98 | 11/13 | 132/254 | 79/520 |
| Ctrl+Z | 63/75 | 13/15 | 131/200 | 81/93 |
| Ctrl+Y | 65/71 | 10/13 | 137/203 | 81/90 |
| mover viga | 67/91 | 11/16 | 96/147 | 74/91 |
| Ctrl+Z viga | 69/88 | 12/14 | 104/169 | 73/80 |

Maior fatia medida 10–13 ms (8 ms + o último passo; `validar_relacoes` ~5 ms é um passo só). A conferência inteira
somou ~65 ms de processador espalhados em 7–8 fatias, ~20 ms a menos que antes (o retrato sai dentro da rodada das
assinaturas). Tempo até o quadro inalterado (a conferência já vinha depois dele). Com o 3D aberto, o bloqueio que
sobra (74–81 ms) é o `RendererVTK.desenhar` (Render do VTK por software no xvfb, 73–80 ms por quadro; no notebook,
com placa, ~0,3 ms) e o `colher_malhas` (12–52 ms): não é a conferência. O P95 de 520 ms do mover pilar com 3D é um
quadro do VTK + colheita de malhas.

Roteiros: privado/DESEMPENHO/m5/ (mover.py = m3/mover.py + cronômetros das fatias e do VTK; igual.py; *.json).

## Pendências

- `colher_malhas` do 3D (até 52 ms num bloco no mover pilar): candidato a fatias como as daqui.
- Medir no notebook (Windows, placa de vídeo) junto com M1a/M2b.
