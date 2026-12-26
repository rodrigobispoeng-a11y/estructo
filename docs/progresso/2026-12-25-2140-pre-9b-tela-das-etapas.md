## 25/12/2026 — PRE.9b: janela «Etapas de montagem»

- Modelo › Pré-moldado › «Etapas de montagem», só no edifício pré-moldado. A janela não trava a tela: regiões em cima, a tabela das etapas no meio e o controle que avança a montagem embaixo.
- «Sugerir etapas» cria a primeira região com o edifício todo e a tabela com até dois pavimentos ou 12 m por vez. «Pôr a seleção na região» vale para o que estiver escolhido na planta ou no 3D (Ctrl+Z desfaz).
- Mudar um piso leva junto as células que ficariam incoerentes: a solidarizada não passa da montada e nenhuma etapa volta atrás.
- Com a janela aberta, o 3D mostra a etapa (verde solidarizado, âmbar montado sem solidarizar, vulto o que falta) e a planta mostra as regiões; ao fechar, voltam as cores de antes.
- Comando novo para a ponte de IA: `atribuir_regiao_de_montagem`.
- O processamento ainda usa só a estrutura acabada, e a janela diz isso; as etapas entram na PRE.10.
- Revisão independente: achou a janela viva depois de trocar o tipo de estrutura, o mapa do aproveitamento que não voltava ao fechar e os enchimentos em cinza. Corrigido, com testes.
- Captura em `docs/capturas/pre-9b-etapas.png`; roteiro em `tools/bench/capturar_pre9b.py`. Testes em `tests/test_etapas_montagem_tela_pre9b.py`.
