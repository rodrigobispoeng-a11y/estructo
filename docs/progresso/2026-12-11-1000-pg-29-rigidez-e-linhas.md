## 11/12/2026 — PG.29: matrizes das barras guardadas no tamanho do pórtico e linhas da grelha mais rápidas

Quinta fatia da frente «Processamento quase instantâneo» (empilhada no PG.28, #1347).

O que mudou (o mesmo resultado, bit a bit):
- `solver/nucleo`: a memória da geometria e da rigidez dos elementos (ES.5/A1) tinha limite fixo de 20 mil. O pórtico
  da OBRA-7 tem 96 mil barras: a memória recomeçava no meio de cada montagem e nenhuma das 13 soluções do pórtico
  (casos, VTN, enrijecido) achava nada guardado (16 s de montagem cada). O limite agora acompanha o maior problema
  montado (uma vez e meia os elementos dele); as soluções seguintes montam em 2–6 s.
- `analitico/grelha._intervalos`: o obstáculo (viga, pilar, furo) com todos os vértices do mesmo lado da linha, com
  folga, sai sem a conta do `_dentro` (que daria a lista vazia).

No fim do `portico_resolvido`, `nucleo.soltar_memorias_grandes()` volta as memórias ao limite fixo e solta as
fatorações: as matrizes do pórtico não ficam presas nos pilares (na OBRA-7 a memória dos 3 processos chegou a 12 GB).

Medida (OBRA-7, nuvem, um processo, com o PG.28): pórtico **738 → 601 s** (main 1292 s). O `repr` do pórtico resolvido
é IGUAL ao da main. Memória: o pico do processo sobe cerca de 1 GB nesse pórtico (matrizes das 96 mil barras).

Testes: `tests/test_portico_rapido_pg29.py` (linhas sorteadas, inclusive sobre faces e rasantes, iguais às da conta
sem o atalho) e `test_solver_memoria_elementos.py::test_limite_acompanha_o_maior_problema`; testes da grelha e do
solver passaram.

Próximo no pórtico: hash canônico do snapshot (`com_hash`/`texto_canonico`, ~8 %), `_sem_o_peso_dos_vazios` e
`ao_lado_de_vazio` da grelha nervurada.
