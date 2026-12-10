## 10/12/2026 — D-1454 texto do aviso K4-PONTUAL-PILAR-SEM-BARRA (lista do revisor da TR.4b)

- `analitico/cargas.py`: o aviso confere se algum lance chega ao nível (`lances_no_nivel`); sem ele, diz que a carga fica
  fora da grelha e do pórtico.
- Teste `tests/test_aviso_pilar_sem_lance_d1454.py` (falha sem a correção). Testes de cargas pontuais passam.
