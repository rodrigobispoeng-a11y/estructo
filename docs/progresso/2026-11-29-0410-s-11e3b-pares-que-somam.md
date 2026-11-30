## 29/11/2026 — S.11e3b: vento × desaprumo só nos pares que se somam

- O que mudou: com `desaprumo_regra_30` ligado, o gerador de combinações (`fundacoes.blocos.cargas.gerar`,
  `analitico.combinacoes.combinacoes`, parâmetro `pares_que_somam`) só junta vento e desaprumo cujas componentes se
  somam, cos(Δ) > 0. A direção sai do nome do caso. `combinacoes.pares_do_projeto` lê o critério; pórtico dos pilares,
  estabilidade, vigas e muro integrado passam o valor.
- Por quê: no edifício de casos extremos da ponte, vento 0° com desaprumo 180° quase anulava o M1 e o γz passava de
  2,4 (pilares parados). O TQS não combina nesses casos (D-376, S.11e3b). Maior γz agora 1,10.
- Testes: `test_desaprumo_regra_30` (pares por oráculo à mão; critério). Relacionados passam (vento, estabilidade,
  P-Δ, blocos, combinações).
- Pendências: aviso do Ca sugerido como o TQS; FAVt com MultH na 2ª ordem dos pilares (D-376, em aberto).
