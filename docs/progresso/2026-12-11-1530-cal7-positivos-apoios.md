## 11/12/2026 — CAL.7 calibração do detalhamento: positivos iguais corridos pelos apoios internos (D-1828)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.7 (empilhada na CAL.6, #1380).
- Achado: o positivo que vai aos apoios parava em cada apoio interno 10φ além da face; o TQS corre as barras iguais de
  ponta a ponta (V12 da OBRA-2: 2 ø8 C=1180 por P19 e P20).
- Mudou: `vigas.armacao._juntar_positivos` (critério `vigas_juntar_positivos_apoios`, `ParametrosArmacao
  .juntar_positivos_apoios`): positivos «até os apoios» de vãos vizinhos com a mesma quantidade e bitola, e o
  porta-estribo de vão sem positivo igual a eles, viram uma barra só, com mesma largura e mesmo fundo dos dois lados do
  apoio, até 12 m (cadeia gulosa da esquerda para a direita, sem emenda nova). Depois dos positivos e antes dos
  reforços: a conferência pela decalada já vê a barra corrida.
- Medido (nuvem): OBRA-2 3 415 → 3 414 kg (TQS 3 882), 687 → 657 posições; OBRA-3 R02 2 892 → 2 891 kg (TQS 2 826),
  522 → 488 posições; nenhum aviso novo.
- Teste: `tests/test_positivos_apoios_cal7_d1828.py` (dois vãos de 5 m: uma barra de −0,075 a 10,075 m; 2 × 6,5 m
  passa de 12 m e não junta; três vãos de 4 m juntam 1–2 e deixam o 3; fundo diferente não junta; porta-estribo do vão
  sem positivo entra na cadeia).
- Pendências: ok visual (capturas V12, V208 da OBRA-2 e V24, V29 da OBRA-3). Fila: no apoio onde a cadeia parte (12 m),
  o TQS sobrepõe as duas barras e o Estructo põe um reforço curto (V29 P9); juntar parte das barras quando a
  quantidade difere entre vãos.
