## 24/12/2026 — CI: pré-teste em 3 partes

- `.github/workflows/testes.yml`: o pré-teste roda em 3 jobs (antes 2). Com muitos afetados, cada job roda dois sextos
  da suíte em seguida (antes dois quartos), cada um com processos novos do pytest.
- Motivo: a suíte cresceu e a meia suíte passou do limite de 60 min do job. Os pré-testes do #2094 e do #2095 foram
  cortados com 42 % a 70 % dos testes rodados, sem nenhuma falha, e o do #2074 levou 44 min. O total de minutos de
  runner continua o mesmo; só fica dividido em 3 jobs, e cada um termina em ~30 min.
- Testes: `tests/test_fila_ci.py` e `tests/test_registros_docs.py` passam.
- Fila cheia: com mais de `PRE_TESTE_CHEIO` (variável do repositório, padrão 6; 3 desde 24/12 04h40 UTC) outros pré-testes rodando, o pré-teste
  de suíte inteira fica leve: só os testes de sempre e os arquivos de teste do próprio PR. Em 24/12, das 00h às 02h UTC,
  ~40 PRs `pronto` juntos ocupavam os 20 jobs hospedados com pré-testes de suíte inteira, e as partes de um lote
  esperaram até 75 min por runner. A suíte inteira continua rodando no lote, e as falhas do lote acham o culpado.
