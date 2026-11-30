## 23/11/2026 — Processamento global sem travar a máquina (D-560)

- Relato: o global travou o sistema inteiro. `estructo/processos_trabalho.py` (novo, sem Qt): número de processos =
  processadores lógicos − 1, limitado pela memória física livre (Windows `GlobalMemoryStatusEx`, Linux
  `/proc/meminfo`); `OMP/OPENBLAS/MKL_NUM_THREADS=1` antes de abrir os processos; processos de trabalho com prioridade
  abaixo do normal (`SetPriorityClass` / `nice`).
- `execucao_global.processos_disponiveis` usa a regra nova; os `initializer` das flechas das vigas, do pórtico e dos
  lances de pilar chamam `preparar_processo_de_trabalho`. Resultado do cálculo inalterado (mesmas chamadas).
- Testes: `tests/test_processos_trabalho.py` (9, contas à mão), `test_global_detalhamento.py` (teste dos processadores
  trocado: antes exigia todos os processadores) e `test_andamento_global.py`: 26 passaram.
- Pendente: medir a memória por processo no Predator e confirmar os valores (D-560); revisão geral de desempenho e
  padronização dos módulos pedida pelo Eng. Rodrigo em 23/11 vai para thread própria.
