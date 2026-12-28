## 27/12/2026 — AS.8b Lotes e fases no 3D, nas Propriedades e nas pranchas

Continuação da AS.8 («Listas e lotes» das peças de aço).

- Cores por lote ou fase: critérios «Lote» e «Fase» no mapa de cores da planta e do 3D, que não pedem processamento e seguem o modelo a cada comando; na vista de
  trabalho do aço, a escolha «Cores». «Colorir no 3D» na janela «Listas e lotes». Legenda com a contagem e uma caixa por lote.
- Painel Propriedades: lote e fase das peças de aço escolhidas, editáveis ali mesmo, também com várias peças. Vale na hora, com desfazer.
- Lista de material das pranchas: colunas LOTE e FASE e o quadro do peso por lote e fase. Sem lotes na obra, a folha é a de antes.
- Parafusos por lote: a fabricação passou a guardar as peças que cada parafuso prende, e ele vai com a última delas a ser montada (D-3642). A planilha de um lote já
  leva os parafusos, os chumbadores e as arruelas dele, e o resumo conta os parafusos de cada lote.
- Template de edifício do escritório: leva as buscas salvas, sem os lotes da obra. Carregar um template não apaga as buscas nem os lotes que o edifício já tem.
- `test_planilha_de_parte_das_pecas` (AS.8) mudou com a regra nova: ele afirmava que a planilha de parte das peças não tinha parafusos nem arruelas.
- Conferência: `tests/test_lotes_no_3d_as8b.py`. A soma dos parafusos por lote é a da obra no galpão, na obra com chapas soldadas e na tesoura cortada, e a leitura
  rápida dos lotes é igual à da lista. Capturas: `tools/bench/capturar_as8b.py`.

- Revisão independente em duas rodadas: o campo do lote não completa mais «Lote 1» para «Lote 10» (também em «Listas e lotes»), a obra com dois edifícios usa o edifício das
  peças, o parafuso do grupo que passa de um vão a outro vai com o vão dele e a legenda rola quando há muitos lotes.

Pendências: AS.8c no roadmap (cada trecho da viga na cor do lote dele).
- Telas e lista de material aprovadas pelo Eng. Rodrigo em 27/12/2026, 12h21 UTC (PR #2820).
