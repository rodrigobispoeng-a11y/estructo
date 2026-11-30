## 30/11/2026 — K.3d5j: perda de carga do TQS nas nervuras partidas da borda do furo e do shaft (D-1077)

- Item: K.3d5j (frente de validação, R4 da ponte, Piso 2 do EST-CT-D4-P2). Decisão do Eng. Rodrigo: «Copiar o TQS por
  critério».
- O que mudou: `estructo/analitico/cargas.py` (`_fatores_das_nervuras_partidas_tqs`, `FATOR_NERVURA_PARTIDA_TQS`),
  dentro do critério de validação `grelha_carga_capitel_tqs`, só G e Q; o critério vale em qualquer nervurada.
- Teste: `tests/test_nervura_partida_tqs_k3d5j.py` (0,588 kN/m de uma nervura, 0,118 do par do .GRE).
- Resultado (G, kN, TQS / agora): P2 17,3/17,8; P4 16,2/17,6; P7 75,4/73,2; P9 70,9/68,1; total 380,7/380,4.
- Pendências: PP dos pilares internos cerca de 7 % abaixo do TQS (o PP fica físico); mola do canto.
