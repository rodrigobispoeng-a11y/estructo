## 11/12/2026 — IU.F47: emendas da vista 3D pela grade de células

Próxima fatia da fluidez do 3D (pedido de não deixar a frente parada).

- Medido depois do IU.F46: `encontros.marcar_emendas` era o maior trecho do `Cena3D.carregar` da OBRA-7 (4,4 s de
  8,8 s): 221 mil buscas em vetor pelos 4 mil lados da laje de cubetas (`_sobre_um_lado`) e 5 milhões de
  `ponto_no_poligono` nos furos (`_dentro`).
- `_lados` guarda também uma grade de células de 0,5 m com os lados cuja caixa toca cada célula (lado que cobre mais de
  64 células fica numa lista olhada sempre; NaN/infinito também); `_sobre_um_lado` só confere os lados da célula do
  ponto a, com as mesmas comparações. `_dentro` guarda a caixa de cada furo (folga de 2·TOL, as contas de
  `ponto_no_poligono`) e só chama a conta completa nos furos cuja caixa tem o ponto.
- OBRA-7: emendas 4,4 → 0,8 s; 3D ao carregar 8,8 → 5,3 s (com o IU.F46). Prismas iguais (dataclass ==) em 11 obras.
- Teste: `tests/test_emendas_grade_iu_f47.py` (varredura completa de antes como referência e oráculo à mão de 560 + 4
  marcas na laje de 144 cubetas).
