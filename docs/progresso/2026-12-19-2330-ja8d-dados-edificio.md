## 19/12/2026 — JA.8d: Dados do edifício e Durabilidade abrem mais leves

O botão Durabilidade abre a aba Cobrimentos dos Dados do edifício. Perfil na OBRA-7 (nuvem, xvfb): a janela validava o
edifício inteiro antes de aparecer (pendências, ~60–90 ms) e preenchia a tabela dos critérios do edifício (~45 ms)
que fica numa aba escondida.

- `JanelaEdificio`: a 1ª conferência das pendências (a de quando a janela abre, que guarda as pendências que o
  edifício já tinha) roda numa volta da tela logo depois de a janela aparecer. Qualquer atualização antes disso (uma
  edição) a faz na hora com o edifício de quando a janela abriu, e só depois confere o edifício editado; as
  atualizações seguintes seguem na hora, como antes (o OK continua travado por pendência nova).
- A tabela dos critérios do edifício é preenchida quando a aba Critérios aparece ou quando alguém lê
  `tabela_criterios`.
- `tools/bench/perfil_comando_janela.py`: perfil de um comando que abre janela, dentro da janela principal com a obra.

Medidas (`tools/bench/medir_aberturas.py`, P50, mesma máquina, alternado com a main 3302298): Durabilidade 305 → 241
ms, Dados do edifício 306 → 267 ms, propriedades do edifício 321 → 282 ms.
Achado para a fila: ao fechar qualquer janela de comando, `_liberar_janelas_fechadas` (IU.F22) chama
`gc.get_referrers`, que percorre o heap: ~190 ms na OBRA-7 logo depois do fechamento.
Testes: `test_ok_dados_edificio_pendencia_antiga.py` (teste novo: edição antes da conferência adiada guarda as
pendências de antes; as duas leituras dos testes que liam as pendências logo ao criar a janela esperam a volta da
tela) e os 25 arquivos de testes da janela (359 passaram).
