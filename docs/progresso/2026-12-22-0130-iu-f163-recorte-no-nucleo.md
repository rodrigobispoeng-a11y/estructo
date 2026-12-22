## 22/12/2026 — IU.F163: o recorte da edição do 3D no núcleo Rust, fora do GIL

Frente do modelador (continuação do IU.F162). O recorte da edição (`encontros.recortar_encontros` com `somente`) corria
em Python na linha de fundo e disputava o GIL com a 2ª etapa da planta; Clipper era desprezível, o tempo era a conta em
Python (vizinhança, cantos, cortes, emendas).

**O que mudou:** `estructo_nucleo.recortar_edicao` (`nucleo/src/encontros.rs`) faz o recorte da edição inteiro em Rust,
com o GIL solto: vizinhança da edição (IU.F161), cantos, recortes em planta, sob e sobre, estacas, cortes 3D marcados
de volta para o Python (`recortar_solido` continua em Python) e as marcas de emenda. O Clipper é o mesmo C++ 6.4.2 do
pyclipper 1.3.0.post6 (cópia fiel em `nucleo/clipper/`, compilada pelo crate `cc`, BSL-1.0), com uma ponte em C. A
soma compensada do `sum()` do Python 3.12+, o `round(x, n)` e a ordem das cadeias foram reproduzidos; prismas lidos
pelo endereço e guardados entre chamadas; marcas de emenda guardadas (até 4096) e em paralelo acima de 20 mil vértices.
Polígono recusado ou id repetido: devolve `None` e o Python faz como antes. `ESTRUCTO_RECORTE_NUCLEO=0` desliga;
`ESTRUCTO_NUCLEO=python` também. A referência em Python segue oficial.

**Prova de igualdade:** `tools/bench/recorte_nucleo_igual.py` compara peça a peça (id, contorno, furos, cotas, emendas,
recorte 3D) contra o Python: 11 obras, ~1.450 recortes sorteados em duas rodadas (sementes 7 e 11), 0 diferenças,
0 recusas. `tests/test_recorte_nucleo_iu_f163.py`: edifício montado à mão (estaca, bloco, pilares em dois pavimentos,
cantos em L, T, X, polilinha, laje com furo, cubeta, escada), plantas sorteadas, recusa, ids repetidos, soma e
arredondamento iguais ao Python, laje nervurada de 5.400 furos (caminho em paralelo).

**Medida sem tela (OBRA-7, LAZER, P50):** apagar viga 17,2 → 5,6 ms; mover viga 19,5 → 4,5; mover pilar 364 → 63 ms
(33 ms na linha que chama). Na tela (nuvem, A/B/A/B, n=8): CPU do recorte na linha de fundo mover viga ~48 → 15 ms,
apagar viga → 14 ms; o 3D na tela não melhorou de forma clara na nuvem (render por software ~110 ms e o recorte ainda
começa 300–570 ms após o comando, esperando a planta). Total e «depois» no ruído.

**Pendências:** medida no notebook; malhas (triangulação GEOS) no núcleo; o início do recorte esperando a 2ª etapa.
