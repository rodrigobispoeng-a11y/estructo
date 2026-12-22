## 13/12/2026 — Fila: pré-teste com 3 processos quando há muitos testes afetados

O pré-teste do #1531 (D-2079, mexe em `estructo/modelo/__init__.py` e em `combinacoes.py`: 1 340 arquivos afetados)
caiu duas vezes na parte 2 por falta de memória no runner hospedado (~99 %, nenhum teste falhou); a mesma parte também
caía na main pura. Com mais de 400 arquivos afetados (ou a suíte inteira), o pré-teste roda com `PYTEST_N=3` em vez de
4: cada parte é meia suíte e cabe na memória; PR pequeno continua com 4.
