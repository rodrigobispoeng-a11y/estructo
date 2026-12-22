## 11/12/2026 — IU.F33: Ocorrências sem validar de novo

- `JanelaPrincipal.atualizar_estado_do_projeto` pega `historico.problemas(memo_documentos)` (thread «Tornar os
  comandos do editor instantâneos», #1342) quando o histórico é do projeto aberto; None (mudou por fora, desfazer,
  validação curta demais para guardar) valida como antes.
- Teste: `tests/test_estado_sem_revalidar_iuf33.py` (sem chamar `validar` e a mesma lista de Ocorrências).
