## 11/12/2026 — IU.F57 desfazer e refazer acham a validação da ação (MS.5a)

- MS.5 (estado do projeto pela diferença), primeira parte. No Ctrl+Z da OBRA-7 o `atualizar_estado_do_projeto`
  validava o projeto inteiro (`Historico.validar_agora`, 50–130 ms): o desfazer não valida e a validação guardada era
  a do estado de antes de desfazer.
- `Historico._validacoes_da_acao`: no `executar`, a validação que valia para o estado antes (a guardada, conferida
  pelo retrato) e a do estado depois, por ação (as últimas 4; a entrada guarda a própria diferença para o id não ser
  reaproveitado). Desfazer ou refazer em ordem volta a um desses estados; se o retrato do projeto confere (mesma regra
  do I4), a validação dele passa a valer (`problemas` e o «antes» do próximo comando). Fora de ordem, ou com mudança
  por fora do histórico, valida como antes.
- Testes em `test_historico_reusa_validacao.py`: depois de desfazer e de refazer a lista guardada é a de validar de
  novo, sem validar; o comando seguinte valida só o «depois»; mudança por fora → valida de novo.
- Janela (xvfb, 3D aberto, OBRA-7): estado do projeto no Ctrl+Z 96 → 24 ms; Ctrl+Z 0,29–0,40 → 0,21 s; Ctrl+Y
  0,31 → 0,25 s; Ctrl+Z da viga 0,31 → 0,27 s.
