## 23/12/2026 — VI.11b2c4

- D-2591: na planta repetida, o pilar que morre na última ocorrência leva a mola da repetição típica (Σ = 2/h), como a grelha
  única do TQS. Era a causa dos momentos do último Tipo em P6 a P8.
- D-2592: o P·e das RPUs se divide seção por seção também com os elos rígidos dos pilares. Era a causa das reações da V4 no P8.
- Placares contra o TQS (linhas fora da meta, antes → depois): 19 tipos 25 → 16; curta no modelo IV 55 → 2; curta no modelo VI
  53 → 47; geometria 6 → 0; obra-padrão sem mudança, 0 fora. Aço necessário: 411/412, 168/168, 166/166, 260/260 e 536/536.
- Testes: 801 de grelha, protensão e modelo VI e 276 de pavimentos repetidos passaram; não rodei a suíte completa.
- Roteiro: `tools/bench/engast_grelha_tqs.py`.
- Pendências: reações das pontas da V3 e da V4 (até 0,9 kN), P10 nos lances 19 e 20 (0,6 kN·m) e, no modelo VI, momentos de P5 a
  P8 5 a 10 % acima (0,2 a 2 kN·m).
