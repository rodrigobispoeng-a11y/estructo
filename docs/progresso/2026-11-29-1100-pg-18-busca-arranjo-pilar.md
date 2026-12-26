## 29/11/2026 — PG.18: a busca do arranjo do pilar para na primeira seção que não passa

Medição da ponte no notebook, edifício de teste do TQS só com cargas verticais e 1 processo: global em 1252 s, com os
pilares em 1055 s (TQS: 199 s). Com vento, os pilares paravam no γz; esta foi a primeira medida do passo inteiro.

Reproduzido aqui: cada lance tem 40 combinações e 1040 seções e chega a testar 94 arranjos do catálogo antes do que
passa. `_primeira_falha_de_secao` pedia a lista inteira de `aproveitamentos_n_constante` de cada N (uma busca de
direção na curva Mx-My por momento, com a busca de t dentro) e só depois procurava a primeira falha.

O que mudou:
- `elu.aproveitamentos_em_ordem`: os mesmos valores, um a um; `aproveitamentos_n_constante` passou a ser a lista dele;
- `arranjos._primeira_falha_de_secao` usa o gerador e para na primeira seção que não passa. O arranjo que passa
  calcula todas as seções, como antes (a memória dos aproveitamentos serve ao resultado).

Conferência: os 10 primeiros lances do global, guardados com as entradas do `menor_arranjo`, dão o mesmo resultado
(arranjo, recusados com as razões, seções e aproveitamentos, floats em hex) em 62 s em vez de 129 s. Teste novo
`tests/test_pilar_busca_rapida_pg18.py` (oráculo: a lista inteira e a primeira falha nela, como antes); 1559 testes
de pilares, ELU, seção e arranjo passando.

Pendência: o arranjo que passa ainda faz 1040 buscas de direção exatas (uns 5 ms cada). Ir além disso muda o algoritmo
e os valores (precisa do ok do Eng. Rodrigo).
