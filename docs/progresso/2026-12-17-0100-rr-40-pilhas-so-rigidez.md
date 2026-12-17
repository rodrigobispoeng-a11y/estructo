## 17/12/2026 — RR.40: pilhas dos esforços copiam só a rigidez do elemento trocado; rigidez trocada só na Iy

Frente «Cortar o tempo do processamento global (8)», item 3 da fila final (flecha da 06-LAZER). Base: main 68e544f.

**Causa:** `nucleo._pilhas` (~5 % da flecha da LAZER) copiava t, k, f e GL de cada elemento trocado a cada iteração,
mas o elemento da barra fissurada sai de `dados_trocando_rigidez` com os mesmos t, f e GL (os mesmos objetos).

**O que mudou:** só a linha da rigidez se copia sempre; t, f e GL só quando o objeto é outro.

**Segunda parte (rigidez da barra fissurada, ~7 % da flecha):** `dados_trocando_rigidez` refazia `rigidez_local`
inteira (axial, torção e os dois planos) para uma barra que só muda a Iy. `_rigidez_so_iy` copia a k do elemento
trocado e refaz só o bloco da flexão em XZ, com as mesmas contas de `rigidez_local`, quando não há GL liberado, mola
nem P-Δ e E, A, G, Jt, Iz são os mesmos bits; fora disso, a conta inteira.

**Medidas (nuvem, OBRA-7, flecha da 06-LAZER gravada do global):** só as pilhas, main 48,5/48,4 s × ramo 47,3/47,2 s;
com as duas partes, main 47,2/45,4 s × ramo 41,7/43,1 s (−8 %). Hash 704e5793dfee igual nas duas.

**Prova:** `tests/test_pilhas_so_rigidez_rr40.py` (seis rodadas de trocas só na rigidez: o lote igual ao laço, em
`repr`; o atalho da Iy igual à conta inteira nos bytes de k, kc, f, fc, kx, kg e índices, e fora dele quando
muda Iz ou A), `test_esforcos_em_lote_rr32.py`.
