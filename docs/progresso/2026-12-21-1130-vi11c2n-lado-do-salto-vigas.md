## 21/12/2026 — VI.11c2n: lado do salto nos 13 pontos da VGESFS (D-2422)

- Item: fila da frente A (obra-padrão × TQS), geometria: «Mk máx» do vão 3 da V2 no Tipo (30,5 %) e na Cobertura
  (23,7 %), ponto 11 junto do P12.
- Causa: as pontas das barras do pórtico batem caso a caso; no ponto 11 cai uma carga da laje (força e momento
  concentrados) e o diagrama salta. O comparador lia sempre o lado direito; a VGESFS lista o cortante do lado
  esquerdo e o momento do lado de dentro do vão (direito na 1ª metade, esquerdo na 2ª): 30 de 30 e 18 de 18 pontos
  com salto nas três plantas (`tools/bench/lado_do_salto_vigas.py`).
- O que mudou: `estructo/tqs/comparar_vigas.py` (`_lado_do_salto`, `_no_ponto` com o lado). Só a leitura do
  comparador: nada de cálculo, dimensionamento ou desenho.
- Placar (geometria, contra a rodada da D-2421): esforços fora da meta 9 → 5 (saem Tipo V2, Cobertura V2, Tipo V1 e
  Cobertura V1, vão 3), na meta 727 → 731/744, na apertada 712 → 715. Obra-padrão: 1596/1596, apertada 1592, igual.
- Também: `tools/bench/por_tqs_solver.py` (solver do FOR*.POR para experimentos de rigidez). No P7 lance 1 o pórtico
  do Estructo bate com o RSX no vento (5,72/0,85 × 5,75/0,83 tf·m) e as cargas do Piso 1 em volta do P7 batem
  (Mx 6,946 × 6,953 kN·m): o eixo menor em G + Q (2,12 × 2,84) é a diferença pequena de dois momentos grandes
  (eixo maior 5,4 kN·m no PP), sensível a ~1 % das cargas das vigas dos pisos de cima.
- Pendências: ponto 6 (meio do vão) com salto, sem medida; o TEV (só a VGESFS medida).
