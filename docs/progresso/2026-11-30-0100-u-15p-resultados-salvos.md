## 30/11/2026 — U.15p resultados guardados ao lado do projeto

- O que mudou:
  - `estructo/resultados_salvos.py`: grava, abre e confere `<projeto>.resultados` (JSON gzip). O arquivo guarda as memórias passo a passo de todos os grupos e as assinaturas do modelo de cada edifício. Grava por um arquivo temporário e troca. Os outros edifícios do arquivo ficam como estavam.
  - `aplicacoes/memorias.py`: `processamentos["salvos"]` entra só no grupo sem processamento na sessão (pilares, vigas, lajes, sapatas com a alavanca, blocos, muros e cortinas).
  - Janela:
    - grava ao fim do global;
    - grava ao salvar quando o processamento foi feito antes do primeiro «Salvar»;
    - no «Salvar como» sem processamento na sessão, copia o arquivo do caminho anterior;
    - lê o arquivo ao abrir o projeto;
    - `_processamentos_do_memorial` passa as memórias válidas. Com o modelo mudado, não passa nenhuma e avisa na barra.
- Dúvida: D-1040 (hipótese adotada; o formato do .estr não muda; o descarte é pelo edifício inteiro).
- Testes: `tests/test_resultados_salvos_u15p.py` (7, um pela janela: processa, reabre e gera o memorial do grupo).
- Pendências: a estabilidade global (S.11) não vai ao arquivo; o descarte por grupo fica para a decisão da D-1040.
