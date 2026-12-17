## 17/12/2026 — RR.39: as grelhas de cima entregues prontas à planta com pilar nascendo

Frente «Cortar o tempo do processamento global (8)». Base: RR.38 (#1759, empilhado no #1758).

**Achado:** a OBRA-7 importada em 16/12 tem o pórtico que não monta («grau de liberdade sem rigidez … RY», nós de
dois pilares; `tools/bench/global_assinatura.py` agora grava `erros`). Sem pórtico, as plantas com pilar que nasce em
viga (RR.18, `sem_primeira`) fazem a 1ª conta depois dele, pela descida das grelhas de cima (D-995,
`pilares_nascendo.carga_de_cima`). Linha do tempo: 206–394 s só com essas plantas (as três maiores ~105 s cada);
perfil (py-spy, todos os processos): ~450 de 527 s de processador em `carga_de_cima`, ~200 s em `_Gerador.gerar` das
grelhas de cima, que a transferência já tinha resolvido em outros processos.

**O que mudou:** `_grelhas_em_paralelo` passa a `_planta_depois_da_grelha` também os futuros das grelhas de cima
(`_grelhas_de_cima`: as plantas dos topos dos lances dos pilares nascendo, de cima para baixo, nível 0); a planta é
mandada quando a dela e essas terminam, e `_pavimento_no_processo` as põe no contexto (`grelha.guardar_grelha`, como a
dela no PG.23). A grelha de cima que falhou fica de fora (a planta a refaz, como antes). Com o pórtico, a planta se
refaz pela normal dele (S.13c) e não desce: nada muda nesse caminho.

**Medidas (nuvem, OBRA-7, global sem pilares, 3 processos):** 470,4 → 350,3 s; plantas depois do pórtico 187 → 66 s;
vigas aaa1cca9219b e docs 44136fa355b3 iguais.

**Prova:** `tests/test_grelhas_de_cima_rr39.py` (as grelhas de cima do caso S.13c; a planta com a de cima entregue
não a gera e sai igual à que gera tudo, com a carga da descida de 40,0 kN à mão; a planta espera a dela e as de cima e
deixa de fora a que falhou), `test_global_rapido_pg23.py`, `test_rr18_nascendo_sem_primeira.py`.

**Fila:** o pórtico da OBRA-7 que não monta (validação: GL RY sem rigidez em dois pilares) segura 100 s de espera com os
processos parados; flechas (66 s, a LAZER 56 s no fim); TÉRREO do hiperestático; RR.9 no notebook.
