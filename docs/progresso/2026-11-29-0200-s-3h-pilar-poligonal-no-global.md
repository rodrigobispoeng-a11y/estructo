## 29/11/2026 — S.3h Pilar poligonal (L, U) no global

- **Pedido:** a ponte TQS viu, ao rodar o EST-TESTE-VALIDACAO, que pilares em L e U não processam no global
  (S2-MOLA-REGRA na grelha e S2-MOLA-LIGACAO no pórtico). Isso travava o CT-D6 (VI.2d).
- **Feito:** `grelha.cordas_no_apoio` (Capo e Lapo pelas cordas do pilar no apoio); mola G7 da grelha
  (`_Gerador._mola_g7_cordas`) e trecho P1 do pórtico (`portico.mola_p1`) pelo retângulo Capo × Lapo quando o pilar
  não tem simetria nos eixos da viga ou a viga chega inclinada num pilar que não é retângulo nem círculo. Hipótese
  D-375 (conservadora para as vigas e lajes), avisos K3-G7-CORDAS e K2-P1-CORDAS. Feito sobre o PR #777 (T.1b2/T.1b3
  mexem nas mesmas molas).
- **Testes:** `tests/test_mola_pilar_poligonal_d375.py` com conta à mão (L 0,50 × 0,40 com abas de 0,20: cordas,
  molas G7 das duas vigas, P1 das duas vigas), equilíbrio da grelha e do pórtico, viga inclinada na L e o global
  (pórtico, grelhas, vigas e pilares) com L e U, também girada a 30°. Os três testes que usavam a L com viga
  inclinada como exemplo de bloqueio passaram ao eixo fora do pilar circular, que continua sem fórmula.
- **Pendências:** conferência contra o TQS no CT-D6 (D-375). U e T com a viga no eixo de simetria continuam pela regra
  antiga (pilar inteiro), a conferir na mesma rodada.
- **Revisão (29/11):** só o Iyz nos eixos da viga leva às cordas (a T girada com a viga no eixo mudava de mola) e o giro fica limitado ao do pilar inteiro; testes da viga a 32° com a conta à mão, da T girada e do eixo fora da L.
- **Conferência no TQS (29/11):** a forma da regra (retângulo Capo × Lapo na grelha e no P1) bate com o GREFOR.LST e o .POR; a U ao longo da alma também usa a lâmina no TQS, então as cordas valem para todo pilar que não é retângulo nem círculo. Falta a medida de Capo (0,372/0,572 no TQS × 0,40/0,60 aqui): pedidos os contornos do TQS.
- **Medida conferida (29/11):** com os polígonos que de fato chegaram ao TQS (truncados pela ponte), as cordas dão os Capo e Lapo do GREFOR.LST nos quatro apoios; falta só a rodada refeita com a L e a U inteiras.
- **Fechada (29/11):** rodada EST-CT-D6-LU com os polígonos inteiros: os 8 apoios da L e da U batem (Capo, Lapo, molas e trecho do .POR); D-375 fechada como regra medida.
