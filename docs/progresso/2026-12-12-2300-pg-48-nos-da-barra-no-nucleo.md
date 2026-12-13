## 12/12/2026 — PG.48 Nós da barra do método geral de uma vez no núcleo

Item G1 do 2º diagnóstico (regras de aceite aprovadas pelo Rodrigo em 12/12: unidades inteiras, sem multiplicar
chamadas pequenas). `_BarraObliqua.estado` chamava `lei.curvatura` nó a nó, cada uma com a chave da memória, o objeto
`PlanoDeformacao` e os arrays do numpy montados em Python. Agora os nós vão de uma vez ao núcleo
(`LeiNucleo.curvaturas`), que guarda a mesma memória da lei (chave pelos bits dos argumentos) e devolve φ, as
flexibilidades e os planos em blocos contíguos. A primeira avaliação (planos ainda vazios) e qualquer nó fora da
cobertura seguem pelo laço em Python.

Medida (nuvem, OBRA-3 P9/P13/P21, dois processos lado a lado, duas rodadas com a ordem trocada): 63,0 → 58,9 s e
64,2 → 59,2 s (−7 %), sha 4b82a56fc783 igual. Teste: `tests/test_barra_nos_rust_pg48.py` (12 barras, 2 seções, com e
sem fluência, resultado e recusas bit a bit com e sem o núcleo).
