## 26/12/2026 — Fila lê todos os PRs abertos, não só os 100 mais novos

Com 109 PRs abertos, a fila (`tools/ci/fila.py`) lia só a 1ª página de `/pulls` (100 por página, os mais novos). O
#2401 (`pronto` e `prioridade`, pré-teste verde) e os empilhados nele (#2407, #2416, #2418…) ficaram na 2ª página: o
lote verde das 02h21 UTC (#2401, #2407, #2416, #2445, #2459, #2502) mesclou só o #2502 e deu os outros como «saiu da
fila», e os lotes seguintes já nem os viam.

`Api.prs_abertos` agora lê página a página até uma vir incompleta (no máximo 10 páginas). Testes em
`tests/test_fila_ci.py`: 109 abertos em duas páginas e exatamente 100 (2ª página vazia).
