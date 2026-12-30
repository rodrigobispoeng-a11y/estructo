## 30/12/2026 — CI: lentos da main com um processo por arquivo

- O notebook foi reiniciado às 13h59 UTC, e os lentos da main rodaram com 2 processos (run 52765124019). A rodada
  caiu às 14h35–14h43 com MemoryError de 3 a 7 MiB nos testes de MEF da metálica (met9r, cascas_lote) e um «access
  violation». A validação longa já tinha terminado às 14h35. O relato do vigia das 09h59 mostrava só os python da
  rodada abertos.
- Hipótese: com o xdist, cada processo roda metade dos lentos, junta a memória dos testes de MEF (4–5 GB) e não a
  devolve ao Windows até o fim, porque a limpeza de memória do conftest (`malloc_trim`) só existe no Linux.
- Mudança: o passo «pytest (main, lentos)» usa `tools/ci/serial.py --processos %PYTEST_N_LENTOS%`. Cada arquivo roda
  num processo próprio, que devolve toda a memória ao terminar, e o padrão é 2 ao mesmo tempo. Cada arquivo ganha um
  `--basetemp` próprio. A saída de cada arquivo sai inteira quando ele termina, e o código de saída é o pior entre
  os arquivos. Sem `--processos`, o serial.py continua como antes.
- Nenhum teste deixa de rodar, e nenhum oráculo muda. Testes novos em `tests/test_fila_ci.py`.
- Pendência: conferir o tempo e a memória da próxima rodada de lentos no notebook.

Acréscimo (30/12, 20h30 UTC): o pré-teste deste PR roda a suíte inteira (mexe em `tools/ci`) e caiu três vezes
seguidas com «The runner has received a shutdown signal» no runner hospedado, sempre a 96–98 % de um sexto da suíte
(partes 2, 3 e 4/6), sem teste reprovado. É a mesma queda por memória acumulada numa rodada longa do pytest de 13/12
(#1528, #1538). Com muitos afetados, cada parte do pré-teste passa a rodar em quatro quartos seguidos (doze avos da
suíte), cada um com processos novos, em vez de duas metades. O custo é uma coleta a mais por quarto, de arquivos menos
numerosos (a coleta é por arquivo da parte); o número de testes não muda.
