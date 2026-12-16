## 16/12/2026 — RR.36: deslocamentos locais dos elementos só quando lidos

Frente «Cortar o tempo do processamento global (7)». Base: main com o RR.34 e o RR.35 (#1746, #1750).

**Causa:** depois do RR.32 o resto de `_esforcos_dos_elementos` era transformar cada linha das pilhas em tupla
(`tuple(a)` dos deslocamentos locais e `tuple(b)` dos esforços), 2 × 16 mil por iteração na 06-LAZER. Desde o RR.33
as iterações que não fecham a etapa só leem os esforços.

**O que mudou:** os deslocamentos locais do lote voltam como (lista, lote, matriz) e viram as mesmas tuplas
(`tuple(ul[i])`, os mesmos `np.float64`) só em `Resolvido.resultado()` (`nucleo._locais_prontos`).

**Medidas (nuvem, OBRA-7, flechas gravadas do global):** A/B alternado com a main no mesmo container: 2ª maior planta
45,3/45,1 → 42,4/42,1 s; 06-LAZER ~64 → 57,1/57,0 s; hashes iguais aos do global (0b6eae8f8865, 19e96fa6291a). Global sem pilares (main atual × ramo): 570,9 → 558,1 s, vigas 7e055cd0d153 e docs 44136fa355b3 iguais (a main mudou de hash com o #1744/#1748).

**Prova:** `tests/test_esforcos_em_lote_rr32.py` (lote = laço de antes, `repr` dos esforços e locais, com as pilhas
guardadas e dados trocados), `test_flechas_remontagem_fl1.py`, `test_montagem_guardada_rr34.py`, `test_solver_nucleo.py`.

**Fila:** `_Calculo.novos` (My nas estações, ~5 s na LAZER), Tᵀ·K·T com ligação rígida (~2,5 s), SuperLU (~15 s,
fica); TÉRREO do hiperestático; RR.9 no notebook.
