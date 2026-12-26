## 23/12/2026 — VI.11b2c6

- D-2594: a ligação P1 da viga ao pilar passa a ter, no plano do piso, a inércia da seção de 1 × 1 m do TQS. Era a causa dos momentos
  do P10 nos lances 19 e 20.
- D-2595 e D-2596: na RPU importada do TQS, o P·e do hiperestático usa o cabo em retas entre os pontos da tabela e pula a barra de
  1 cm da face do pilar nos mesmos casos do TQS. Reações do Tipo 1: P5 0,491 × 0,491 tf e P6 −1,185 × −1,185 tf.
- Placar da versão de 19 tipos contra o TQS: 9 linhas fora da meta → 0; fora da meta apertada (2 % em esforços e reações), 7. Aço
  necessário 412/412 na meta de 5 %. A reação da V4 no P8 do Tipo 1, que diferia 1,4 kN, saiu da lista.
- Placar da curta no modelo VI: 2 fora da meta, as mesmas do P7; esforços na meta apertada de 94 para 96 %, reações de 64 para 62 em
  64 (V3 e V4 da Cobertura, reação mínima a 2,0 %).
- Placar da curta no modelo IV: 2 fora da meta → 0; aço necessário 168/168.
- Testes: os 65 arquivos de hiperestático, RPU e Modelo VI e os novos passaram. Dos 84 arquivos da ligação P1 e do solver, rodados com
  a primeira versão da D-2594, só o equilíbrio do Modelo VI falhou, por precisão; a versão final corrige isso e só ele e os do item
  foram repetidos. Não rodei a suíte completa.
- Pendências (VI.11b2c7): as 2 linhas do P7 na curta e a inércia da P1 com pilar C30 e viga C35. A D-2594 vale para toda obra com ligação
  P1, e os placares da obra-padrão, da geometria e das obras reais ainda não foram repetidos com ela.
- Revisão independente: cálculo aprovado; registros acertados.
