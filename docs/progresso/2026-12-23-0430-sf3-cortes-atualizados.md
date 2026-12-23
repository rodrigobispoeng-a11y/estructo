## 23/12/2026 — SF.3 e SF.4: cortes do edifício atualizados com o modelo e «Atualizar folhas» pela IA

- Item: SF.3 e SF.4 (`docs/roadmap/43-sf.md`, fila do SF.1).
- **Defeito achado:** «Atualizar folha» e a emissão só refaziam a planta, o corte esquemático e as notas. A folha
  «Cortes» (e a locação geral dos eixos na folha de locação) perdia a marca «Desatualizada» com o desenho do «Gerar
  detalhamento», e saía assim na emissão.
- **O que mudou no desenho:** `planta_folha.TIPOS_DO_EDIFICIO` (corte do edifício e locação geral) entra no refazer da
  tela e no dos processos da emissão, com a marca da estrutura (EM.25): sem mudança no modelo, não refaz. O corte
  apagado do edifício deixa o desenho guardado.
- **O que mudou na marca** (também na revisão da folha emitida, D-345): cota, texto, eixo e carga não marcam cortes nem
  perspectivas; o pavimento encartado marca a folha que o leva; mudar a linha de um corte marca as plantas que a
  desenham e a folha dele (`invalidacao.marcar_cortes`; as linhas não passam pelo `Historico`).
- **Filtro pela faixa do corte: não feito.** Os cortes automáticos olham do terço do edifício para o lado maior; dois
  por folha cobrem 8/9 da planta, e o filtro quase nunca tiraria a marca.
- **IA:** `atualizar_folhas` e o campo `desatualizada` em `listar_folhas`; sem tela, recusado.
- **Medida (edifício-exemplo, `tools/bench/capturar_sf3.py`):** atualizar a folha de cortes 0,28 s; alterar uma viga
  5 a 6 ms com a marca.
- Testes: `tests/test_folhas_cortes_sf3.py` (oráculo à mão: fundo da V2 no corte de 2,60 para 2,40 m) e
  `tests/test_mcp_atualizar_folhas_sf4.py`.
- Aprovado pelo Eng. Rodrigo em 23/12/2026. Pendências: SF.5 (tabela geral de cargas da locação) e SF.6 (sobras da revisão).
