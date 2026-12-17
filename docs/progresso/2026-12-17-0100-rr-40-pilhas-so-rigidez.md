## 17/12/2026 — RR.40: pilhas dos esforços copiam só a rigidez do elemento trocado

Frente «Cortar o tempo do processamento global (8)», item 3 da fila final (flecha da 06-LAZER). Base: main 68e544f.

**Causa:** `nucleo._pilhas` (~5 % da flecha da LAZER) copiava t, k, f e GL de cada elemento trocado a cada iteração,
mas o elemento da barra fissurada sai de `dados_trocando_rigidez` com os mesmos t, f e GL (os mesmos objetos).

**O que mudou:** só a linha da rigidez se copia sempre; t, f e GL só quando o objeto é outro.

**Medidas (nuvem, OBRA-7, flecha da 06-LAZER gravada do global, A/B alternado):** main 48,5/48,4 s × ramo 47,3/47,2 s,
hash 704e5793dfee igual.

**Prova:** `tests/test_pilhas_so_rigidez_rr40.py` (seis rodadas de trocas só na rigidez: o lote igual ao laço, em
`repr`), `test_esforcos_em_lote_rr32.py`.
