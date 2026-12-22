## 22/12/2026 — VI.11c3f: Tipo V8 no P9 pelo .GRE em 3 casas, folga das 3 casas no aço (opção) e bitola do pré-dimensionamento (D-2493, D-2494)

- **Item:** VI.11c3f (fila da frente A: Tipo V8 no P9, positivos com torção da Piso 2 V2/V8, ponta da Piso 1 V4 da
  geometria especial).
- **Tipo V8 no P9 (D-2493):** o +0,23 % do Mk do apoio vem da permanente e da acidental da grelha (+1,0/+1,15 % na
  carga do vão), e é o arredondamento das cargas do FOR0005M.GRE a 3 casas em tf/m. Com `grelha_cargas_tres_casas_tqs`
  o Estructo dá 3 ø16 e As 6,23/6,04, igual ao RELGER. Opção nova `validar_obra --folga-tres-casas-aco`
  (`comparar_vigas.GRUPOS_FOLGA_VARIANTE_ACO`): a folga da D-2354 também nas linhas de aço; sem ela, nada muda.
  Medido: aço das vigas a 1 % obra-padrão 277 → 280/281 (2 %: 281/281), geometria 130 → 131/132.
- **Ponta da Piso 1 V4 da geometria (D-2494):** o RELDTFNG mostra a bitola fixada num pré-dimensionamento e o número de
  barras achado num laço com a bitola fixa. A regra pela As do piso explica a V4 mas erra 17 outras
  (`tools/bench/bitola_predim_reldtfng.py`: 260/277 contra 275 da escolha direta): o pré-dimensionamento usa outro
  momento. Código sem mudança.
- **Positivos com torção da Piso 2 V2/V8 (D-2492):** não é d′ nem mesa: o RELDTFPS da Piso 2 V2 vão 1 dá M,max 220,7
  tf·cm no ponto 6 e As 1,58, a mesma As do pico do Estructo (221,9 tf·cm); nos 13 pontos o diagrama do Estructo fica
  0,7 % abaixo (dentro da meta de esforços). Na V8 o pico é a carga da viga que apoia perto de 2,8 m, e os pontos dos
  dois lados caem em posições diferentes. O critério segue desligado.
- **Ferramentas:** `bitola_predim_reldtfng.py` (novo); `linhas_validar_obra.py` grava o critério da linha no CSV.
- **Testes:** `tests/test_folga_tres_casas_aco_d2493.py` (contas à mão) e os da D-2354, passando.
- **Pendências:** decisão do Eng. Rodrigo sobre ligar a folga do aço por padrão (cartão); Piso 2 V5 vão 5 (+) 1,1 %.
