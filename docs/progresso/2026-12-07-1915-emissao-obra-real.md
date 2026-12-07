## 07/12/2026 — Emissão de obra real × emissão do Estructo (OBRA-3)

- Pedido do Eng. Rodrigo (07/12, thread «Comparar a emissão da obra do Ronaldo»): importar uma obra do TQS, gerar todas
  as plantas, detalhamentos e perspectivas e comparar lado a lado com a emissão real, de forma automatizável.
- `tools/emitir_obra.py`: importar do TQS → Processar com detalhamento → Gerar detalhamento (todas as categorias) →
  Emitir DXF+PDF, na janela principal fora da tela (janelas modais respondidas). OBRA-3: 36 folhas em ~15 min.
- `tools/comparar_emissao.py`: casa folhas da entrega e do Estructo pelo tipo do código e monta as capturas lado a lado
  e a contagem por tipo; teste `tests/test_comparar_emissao_07_12.py` (classificação pelo código).
- Relatório e capturas da obra (dados do cliente) só no material privado: privado/OBRA3-EMISSAO/.
- Pendências: as diferenças encontradas (planta em 1:75, id interno no título de pilares igualados, folhas de pilar com
  pedaços da prancha do TQS, tarja de recusa em laje com armação importada, cortes do edifício, folha de lajes
  positiva/negativa, notas da locação) aguardam a decisão do Eng. Rodrigo.
