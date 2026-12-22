## 15/12/2026 — RR.25 pórtico montado enquanto as grelhas rodam

Frente RR (thread «Cortar o tempo do processamento global (3)»).

- Linha do tempo da OBRA-7: o processo do pórtico ficava parado até todas as grelhas da transferência terminarem
  (~156 s) e só então gerava e carregava o pórtico (~30 s), que não depende das grelhas.
- Agora, com o processo do pórtico à parte e um processador lógico sobrando (`_portico_cedo`: processadores ≥
  processos + 2), ele começa junto com as grelhas; `portico_resolvido(antes_das_grelhas=)` espera o arquivo das
  grelhas (`_esperar_grelhas`, gravado inteiro e renomeado por `_entregar_grelhas`) depois de montar e carregar o
  pórtico e antes do hiperestático e da transferência. A falha das grelhas chega pelo arquivo e sobe no pórtico; o
  arquivo some depois de lido (ou se o pórtico falhar antes).
- Medidas (nuvem, 4 processadores, sem pilares): com 3 processos o pórtico cedo disputava processador com as grelhas
  (grelhas +24 s, global 496 → 505 s): por isso só com processador sobrando. Com 2 processos
  (`tools/bench/global_processos.py`, simula o notebook com 6 processos em 16 processadores): global 701 → 652 s,
  pórtico pronto 347 → 294 s; vigas d27414bdb720 e documentos 9143ba07197b iguais.
- Testes: `tests/test_rr25_portico_antes_das_grelhas.py` (entrega e espera, falha que sobe, `antes_das_grelhas` antes
  da transferência com o mesmo pórtico) e os testes do global.
- Pendência: medir no notebook (RR.9).
