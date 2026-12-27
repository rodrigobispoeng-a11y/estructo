## 26/12/2026 — Fila: teste da central de perfis fecha a janela principal

Item: infraestrutura da fila de lotes (sem item de roadmap).

- `tests/test_central_perfis_bp1.py::test_na_janela_principal` (BP.1, #2510) deixava a janela principal viva. Quando ele
  caía no mesmo processo de `test_vista_documento.py` ou `test_vista_planta.py`, o Esc desses testes falhava, e o lote
  caía por um PR que não tinha culpa. Achado pela thread da fluidez (#2571).
- Correção: `qtbot.addWidget(j)`, que fecha a janela no fim do teste. Nenhum valor esperado mudou.
- Conferido: os três arquivos juntos, na mesma ordem, falhavam antes e passam depois.
