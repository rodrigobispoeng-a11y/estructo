## 22/12/2026 — VI.11d3c3: aço necessário dos pilares comparado no arranjo escolhido pelo TQS (D-2453)

- **Item:** VI.11d3c3 (fila do 3º placar do modelo-padrão de cargas especiais: dimensionamento dos pilares).
- **Achado (`tools/bench/pilares_lance_cargas.py`, obra importada no notebook):** com a mesma combinação, os mesmos Nd e
  Md (≤ 1–2 %) e 1ª ordem nos dois, o Estructo pedia 20–25 % menos «As nec.» (P10 L9 16,3 × 21,5; P7 L2 68,0 × 84,9).
  O necessário do TQS é o do arranjo que ele escolheu (Nb, NbH, NbB da LISPIL), e o Estructo arma com mais barras nas
  faces perpendiculares à flexão. Com as barras do TQS, o Estructo fica a poucos %.
- **O que mudou:** a LISPIL lê o arranjo da linha do lance (`LanceLispil.arranjo`); `as_necessario.
  as_necessario_no_arranjo` (seções do lance, barras na distribuição de outro arranjo retangular, bisseção que sobe o
  fator se preciso); o comparador põe no placar o necessário do Estructo no arranjo do TQS e deixa o do arranjo
  próprio informativo. Seção quadrada: as duas orientações, fica a maior (hipótese conservadora).
- **Medido (EST-OP-CARGAS-16B, só os pilares, sem a folga do caso 1 × soma):** aço necessário dos pilares 177/271 →
  268/271 na meta; sobram P11 L6 (+22 %) e o lance 2 do P1 e do P5 (+11 %), todos acima do TQS.
- **Testes:** `tests/test_pilares_as_nec_arranjo_tqs_d2453.py` (oráculo da compressão centrada, 34,30 cm²); testes de
  pilares do comparador, da LISPIL/ASFOCS e do As necessário (116).
- **Pendências:** P11 L6 e lance 2 do P1/P5; lance 1 de P1–P11 e P15 «nenhum arranjo passa» (emenda 2·As > 8 %·Ac)
  onde o TQS não dimensiona; linhas discretas de armadura e estribo seguem diferentes por escolha de arranjo.
