## 24/12/2026 — CI: pré-teste em 3 partes

- `.github/workflows/testes.yml`: o pré-teste roda em 3 jobs (antes 2). Com muitos afetados, cada job roda dois sextos
  da suíte em seguida (antes dois quartos), cada um com processos novos do pytest.
- Motivo: a suíte cresceu e a meia suíte passou do limite de 60 min do job. Os pré-testes do #2094 e do #2095 foram
  cortados com 42 % a 70 % dos testes rodados, sem nenhuma falha, e o do #2074 levou 44 min. O total de minutos de
  runner continua o mesmo; só fica dividido em 3 jobs, e cada um termina em ~30 min.
- Testes: `tests/test_fila_ci.py` e `tests/test_registros_docs.py` passam.
