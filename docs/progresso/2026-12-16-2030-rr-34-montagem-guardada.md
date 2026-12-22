## 16/12/2026 — RR.34: montagem e redução da flecha com a estrutura guardada

Frente «Cortar o tempo do processamento global (7)». Base: main 934ed54 (pós #1737). OBRA-7 importada nesta nuvem
(engaste parcial 0,9), global sem pilares (`GRUPOS=formas,grelhas,portico,lajes,vigas DETALHAR=0`).

**Medida antes** (py-spy da flecha da 06-LAZER, 88 s, 16.456 barras, ~50 resoluções por passada): montagem 16 %
(laço por elemento e COO → CSR), redução 9 % (transformação das ligações refeita em toda iteração, Tᵀ·K·T),
fatoração SuperLU 18 %, esforços dos elementos 12 %, `_Calculo.novos` 9 %, `_Rigidez` das barras trocadas 10 %.

**O que mudou:** `nucleo.MontagemGuardada`, passada por `snapshot.ResolucaoComTrocas` (uma por passada do momento
imposto) e partilhada pelas etapas de `els_grelha._resolver_caminho`:
- valores (144) e cargas (12) de cada elemento em vetores contínuos; a cada chamada só os `_Dados` trocados (por
  identidade) se regravam; F continua um `add.at` na mesma ordem;
- `coo_matrix(...).tocsr()` vira a permutação da própria scipy (`coo_tocsr` + `csr_sort_indices` com marcas) e a soma
  dos repetidos da esquerda para a direita (`add.at`), como `csr_sum_duplicates`;
- T, GL presos e livres guardados enquanto nós, ligações, apoios, GL ativos e molas forem os mesmos (ou iguais);
  sem ligação rígida, Kr e a matriz dos livres viram um índice nos valores de K (com os mesmos zeros em K).
Cada atalho é conferido na 1ª vez contra a conta da scipy (bits dos valores e índices); diferente, fica desligado.
A 06-LAZER tem ligação rígida: lá só a T guardada vale (Tᵀ·K·T continua pela scipy, ~3 % da flecha).

**Medidas (nuvem, mesma obra, flechas gravadas pelo `flechas_captura`):** flecha da LAZER isolada, 2 rodadas:
84,2/82,7 → 69,1/67,8 s, hash 0b6eae8f8865 igual ao do global. No global: 14 flechas 307,1 → 256,4 s de CPU
(LAZER 84,8 → 71,7; 2ª maior 64,8 → 52,5); global 670,6 → 656,9 s (uma rodada sem captura deu 704,7 s: ruído da
nuvem; as flechas correm em 3 processos e o fim depende do resto). Vigas e7f4ea3dab8d e docs 44136fa355b3 iguais.

**Prova:** `tests/test_montagem_guardada_rr34.py` (grelha com e sem ligação rígida, Iy trocado em 5 barras por
iteração, torção zerada que muda os zeros de K, troca de problema na mesma guardada, permutação × scipy com repetidos
em escalas de 1e-8 a 1e8; o oráculo é o `resolver` sem nada guardado, bits dos deslocamentos, reações e esforços) e os
de `test_flechas_remontagem_fl1.py` (resolução com trocas = montagem inteira, bit a bit).

**Fila:** Tᵀ·K·T com ligação rígida por índices guardados (~2,5 s na LAZER); `_Rigidez` das barras trocadas (~7 s);
`_Calculo.novos` (~7 s); esforços dos elementos (~9 s); SuperLU (~15 s, inevitável com resultado idêntico); TÉRREO do
hiperestático; RR.9 no notebook.
