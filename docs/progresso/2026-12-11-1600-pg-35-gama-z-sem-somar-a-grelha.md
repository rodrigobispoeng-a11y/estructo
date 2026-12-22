## 11/12/2026 — PG.35: γz e FAVt sem somar a grelha inteira a cada combinação

Fatia da frente «Processamento quase instantâneo» (empilhada no PG.31, #1357). O perfil da 2ª ordem global dos
pilares da OBRA-7 (24 combinações de ELU, γz e FAVt, num processo só antes dos processos de trabalho) mostrou:
- 15 % em `combinar`, chamado em cada `gama_z` só pelos deslocamentos de alguns nós: somava a grelha inteira
  (deslocamentos, reações, esforços e cascas de todos os casos) a cada combinação;
- 45 % em `deslocamento_combinado` estação a estação: conferência da superposição e chave da memória refeitas a cada
  ponto de Gauss, e cada caso procurado na memória geral;
- as pontas das barras refeitas a cada chamada.

O que mudou (o mesmo resultado, bit a bit):
- `combinacoes.deslocamentos_nodais`: só os nós pedidos, somando os casos na ordem de `_soma` (o mesmo valor de
  `combinar(...).deslocamentos[nó]`), com os mesmos avisos e recusas.
- `combinacoes.deslocador`: a função (barra, x, lado) → deslocamento combinado, com a superposição conferida uma vez e
  o dicionário de cada caso pego uma vez; a mesma soma 0,0 + f·v na mesma ordem. A memória do PG.31 passa a ser um
  dicionário por (snapshot, caso).
- `desaprumo.gama_z`: usa os dois; a projeção nos eixos é a mesma `sum` (compensada no Python 3.12+) dos mesmos três
  termos, numa lista; barras e pontas guardadas no snapshot (fora dos campos, como o índice dos nós).

Medida (OBRA-7, nuvem, pórtico guardado em pickle, mesma máquina, as duas ao mesmo tempo): 2ª ordem global das 24
combinações **395 → 234 s**; impressão digital de `segunda_ordem_global` (repr dos γz e das combinações majoradas)
IGUAL (c7354309ea23, a mesma da rodada anterior com o pórtico montado na hora).

Testes: `tests/test_gama_z_rapido_pg35.py` (deslocamentos nodais iguais aos do `combinar` em todos os nós e
combinações, com o sinal; deslocador igual ao `deslocamento_combinado` em todas as barras, com e sem a memória, com o
zero negativo e os dois lados; γz de todas as combinações igual à conta de antes). `test_pilares_rapido_pg31.py`
conta as entradas da memória pelo dicionário de cada caso.

Fila: o resto da 2ª ordem é o próprio laço por ponto de Gauss em Python (~60 %); vetorizar exige reproduzir a soma
compensada do Python, fica para depois. Próximo: a busca do arranjo retangular dos pilares.
