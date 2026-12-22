## 16/12/2026 — VI.11z18: o comparador de vigas tira a envoltória dos 13 pontos das combinações no próprio ponto

- Item: validação da obra-padrão (VI.11), esforços das vigas fora da meta onde o Mk troca de sinal (Tipo V5 vãos 2 e 3
  junto do P16, Piso 2 V5, Cobertura V5, Transição V3/V5).
- Achado: o comparador interpolava a envoltória do Estructo entre as estações. A envoltória de máximos é convexa onde
  as combinações se cruzam, e a interpolação fica acima do máximo verdadeiro (Tipo V5 vão 2, ponto 5/12: −0,74
  interpolado × −1,27 do TQS; no ponto, pelas combinações, bate). A VGESFS/TEV do TQS dá o máximo das combinações em
  cada ponto.
- Mudou: `comparar_vigas` calcula máximo e mínimo de M e V de cada ponto pelas combinações ELU do esforço guardado (só
  quando a envoltória do dimensionamento é a delas; senão interpola como antes). Cálculo e desenho não mudam.
- Efeito (pickle das vigas com a VI.11z17, `tools/bench/placar_vigas_pickle.py`): esforços das vigas dentro da meta
  571 → 580/588 (> 10 %: 6 → 3); reações e aço iguais.
- Testes: `tests/test_comparar_vigas_envoltoria_no_ponto_vi11z18.py` (oráculo à mão) e os do comparador.
- Pendências: Transição V4 vãos 1 e 2 no apoio P10 (Mk máx com vento: 3,25 × 2,31 e −3,11 × −3,82), Tipo V10 (Mk− no
  apoio −0,61 × 0).
