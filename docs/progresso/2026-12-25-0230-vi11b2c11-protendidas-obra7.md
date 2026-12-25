## 25/12/2026 — VI.11b2c11: protendidas da OBRA-7 × TQS

**O que mudou**
- Importação: a planta atual das RPUs quando a pasta tem mais de um arquivo (D-2663; faltavam 5 pavimentos), como o TQS leu os momentos em cada
  RPU (D-2668) e a acomodação da ancoragem que a obra usou (D-2669).
- Grelha: apoio da viga no pilar declarado com o eixo fora da seção (D-2660), passo das nervuras pelos vazios lançados (D-2661), faixa maciça de borda
  larga em tiras de 0,60 m (D-2666) e, no Modelo VI, as RPUs pela grelha com 0,3·Ic nas lajes e 0,4·Ic nas vigas (D-3010).
- RPU: a que está sobre viga protendida usa os esforços da viga (D-2662); a nervura transversal não é faixa maciça (D-2664); o pico na RTE é por metro
  da RPU (D-2667); a viga da faixa só conta no hiperestático onde tem barra (D-2665).
- Pórtico do Modelo VI: a linha da laje que cruza a viga junto do pilar liga à viga, que segue contínua sobre ele (D-3012).
- Mantido diferente do TQS por decisão do Eng. Rodrigo: momento médio da RPU = total ÷ largura (D-3011).

**Oráculos:** contas à mão nos testes (viga com molas nas pontas, partes de inércia, equilíbrio) e leituras do TQS (RPU-DAT, .GRE e
superelemento). As expectativas de `test_hiperestatico_inercia_d1231.py` e `test_hiper_secao_da_faixa_d2931.py` mudaram pela leitura mais ampla da D-2665.
Revisão independente: um erro corrigido (dois pilares quase encostados na mesma viga).

**Placar das RPUs (204 em 8 pavimentos; na meta e mediana da diferença):** área 175 (1,1 %), P(t = 0) e P∞ 201 (1,2 %), excentricidade 182 (1,4 %),
M de peso próprio 36 (9,2 %), M quase permanente 42 (9,8 %), hiperestático 27 (11,2 %), tensões QP 46 (9,4 %), passiva 7 de 198 (37 %).

**Classificação do que fica fora**
- Momentos e tensões: regra da média (D-3011). Pela mesma regra as duas grelhas concordam: 1,9 a 4,7 % em peso próprio e 4,0 a 6,4 % no hiperestático (TÉRREO, GARAGEM e TIPO-01).
- Passiva: o TQS desconta a protensão da mínima e a limita a 0,05 %·Ac; o Estructo usa a mínima da Tabela 19.1 da NBR 6118 (a favor da segurança).
- Área e inércia em 29 das 204: RPUs junto do maciço de borda ou sobre a viga larga, em que o TQS soma só as nervuras inteiras da faixa e o
  Estructo mede o concreto cortado (até 15 %; 27 % na RPU 4 do TÉRREO, sobre a viga de 1,22 m); e RPUs cuja largura no resultado do TQS não é
  mais a do editor (RPUs 6 e 10: 3,74 m contra 6,67 e 4,16 m), em que a área por metro é igual.

**Placar das vigas e da obra inteira:** PLACAR_GERAL

**Outras obras-padrão:** SEM_REGRESSAO

**Pendências:** VI.11b2c12 (malha da grelha nas faixas maciças) e VI.11b2c13 (lajes sem RPU do Modelo VI pela grelha reduzida). Reprocessar
edifícios com RPU no Modelo VI, nervurada com passo diferente da fôrma ou faixa maciça larga, viga apoiada em pilar fora do eixo e RPUs importadas do TQS.
