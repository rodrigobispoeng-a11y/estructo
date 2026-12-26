## 30/11/2026 — K.3d5: laje lisa sobre pilar sem viga no centroide, como o TQS (D-1070)

Frente de validação (R4 da ponte, CT-D4 parte 2). Momento dos pilares internos sob laje lisa 4 a 6× o do TQS.

- Causa: apoio G11 por face (D-186) em pilar sem viga; a linha da malha 10 cm fora do eixo leva a reação ao pilar
  com o momento de transporte F·e na transferência (S.3b).
- Correção (`analitico/grelha.py`): pilar no meio da laje maciça, sem viga, vai ao nó no centroide (mola do pilar
  inteiro, Z preso) com barras rígidas das faces (G14) e ponta plastificada de 0,01 m com I/40 (G13), como o .GRE do
  Piso 1 do EST-TESTE-VALIDACAO no TQS V26. Critérios novos `grelha_pilar_sem_viga_no_centroide` (1) e
  `grelha_comprimento_plastificado_pilar` (0,01 m).
- Testes novos (`test_grelha_pilar_na_laje.py`): nó no centroide e mola 4·E·I·Σ/4 à mão; ponta pela inércia em série
  à mão (0,05/0,44); pilar de borda sem viga continua no G11; momento levado ao pilar = k·θ da mola (estática).
- Testes do G11 por face (D-186) passam a ligar o critério 0 no cenário deles; L.7c1, L.7c2 e o comparativo M1–M3 com
  o CalcPunc fixados na grelha antiga até a revalidação (K.3d5b; o oráculo do app só muda com o ok do Rodrigo).
- Resultado: P7 lance 1 (PP + G + Q) de 10,4 para ~2,2 kN·m; números na D-1070.
- Pendências: K.3d5b (malha que para na face como o TQS e revalidação das faixas e da punção do Piso 1), K.3d5c
  (nervurada com capitel, Piso 2 da R4).
