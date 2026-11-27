## 27/11/2026 — varredura do editor pela tela; «Ferro em corte» do pilar volta a entrar no desenho (17h10)

**Item:** fila da frente do editor de armaduras, item 5 (HANDOFF, «Revisão do editor de armaduras»).

**O que mudou:**
- `tests/test_varredura_editor.py::test_ferramentas_da_tela_sorteadas_mantem_as_invariantes` (`lento`): pela
  `VistaDocumento`, 60 ferramentas sorteadas entre as 78 do editor por documento (15 documentos das fatias), com seleção
  antes ou não, cliques perto dos objetos, Enter, U, desfazer e refazer. Confere documento válido, ids únicos, relação
  de ferros, recusa sem nome interno nem mensagem do Python, e desfazer tudo.
- Falha achada: o «Ferro em corte» do pilar punha `vinculo = None` no croqui copiado do longitudinal; o editor (que
  valida a diferença) recusava sempre com «vínculo do ferro deve ser texto e cotas_trechos sim ou não». Os testes do
  comando aplicavam a diferença direto, sem validar. Agora `vinculo = ""`; teste
  `test_ferro_em_corte_pelo_editor_entra_no_desenho` (falha sem a correção).

**Pendências:** nenhuma desta fila.
