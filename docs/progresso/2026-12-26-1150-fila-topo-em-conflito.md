## 26/12/2026 — Topo do lote em conflito com a main deixa entrar o de baixo

O lote das 11h07 UTC (#2440, #2421, #2438, #2475) passou verde, mas nada entrou. A fila escolheu o #2421 como topo
(ele contém o #2440) e, como a main andou durante o lote, ele deu 405 (conflito). O #2440, limpo com a main e com o
mesmo commit testado, ficou de fora, e o lote verde se perdeu, pela terceira vez no dia para o #2440.

`tools/ci/fila.py` (passo 1b): quando um topo não mescla, os de baixo que ele cobria, com base na main e o mesmo commit
do lote, entram um a um. O topo continua aberto para juntar a main. Testes em `tests/test_fila_ci.py`.
