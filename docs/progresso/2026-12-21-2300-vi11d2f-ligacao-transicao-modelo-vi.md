# 21/12/2026 23h00 — VI.11d2f: ligação viga–pilar na planta de transição (D-2440, aberta)

- Placar d2408 (notebook): EST-OP-TRANS-5 238 fora (reações 97 %, esforços 93 %, aço 95 %); EST-OP-TRANS-16 569 fora
  (96 / 96 / 91 %). Maiores: 1º lance dos pilares e pontas das vigas da Transição; R mín da V6/V8 no V1 no TRANS-16.
- Pórtico barra a barra (caso «- VTN»): seções, N e flechas iguais; a diferença é a ligação viga–pilar das vigas que o
  TQS deixa só no pórtico (V1, V5, V6, V8). No superelemento a viga do pórtico entra no nó central de outra viga do pilar
  (P1 dela em flexão, quase rígida); sozinha no pilar, P1 do pórtico em paralelo com a do superelemento. Variantes do
  Estructo confirmam pelas pontas (sem flexibilizar: P3, P10, P12, P14; P1 dobrada: P1, P5). D-2440 aberta com a tabela.
- Roteiros novos em tools/bench: portico_tqs_no, portico_tqs_p1, grelha_tqs_no, portico_estructo_pontas; DZ nos de
  região. Nada muda no cálculo.
- Pendente: variantes de posição para separar a regra da numeração; critério padrão = TQS; placar no notebook.
