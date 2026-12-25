## 25/12/2026 — VI.11b2c11: protendidas da OBRA-7 × TQS

**O que mudou**
- Importação: a planta atual das RPUs quando a pasta tem mais de um arquivo (D-2663; faltavam 5 pavimentos), como o TQS leu os momentos em cada
  RPU (D-2668) e a acomodação da ancoragem que a obra usou (D-2669).
- Grelha: apoio da viga no pilar declarado com o eixo fora da seção (D-2660), passo das nervuras pelos vazios lançados (D-2661; a faixa maciça de borda
  larga em tiras, D-2666, ficou com a regra da D-2995, da main) e, no Modelo VI, as RPUs pela grelha com 0,3·Ic nas lajes e 0,4·Ic nas vigas (D-3010).
- Malha das nervuradas, lida no .GRE do TQS: coluna de células sem cubeta com furos em tiras pelas bordas dos furos, uma vez só (D-3013); faixa
  maciça de borda desde a ponta livre da laje (D-3014); célula sem fôrma rente à viga de borda sem linha própria (D-3015); linha da laje que
  atravessa o pilar em que uma viga acaba e nenhuma outra passa (D-3016); nervura larga cortada nas bordas dos furos (D-3017).
- RPU: a que está sobre viga protendida usa os esforços da viga (D-2662); a nervura transversal não é faixa maciça (D-2664); o pico na RTE é por metro
  da RPU (D-2667); a viga da faixa só conta no hiperestático onde tem barra (D-2665).
- Pórtico do Modelo VI: a linha da laje que cruza a viga junto do pilar liga à viga, que segue contínua sobre ele (D-3012); a viga que acaba na face do pilar menor
  que nasce em cima vai ao nó central, e a ligação de 0,10 m sai para o lado do TQS (D-3018; V901 do TELHADO: pico do peso próprio de 324 para −61 kN).
- Pilares: a envoltória do momento mínimo leva a 2ª ordem sempre que λ ≥ λ1, também na combinação dispensada (D-3019; o P1 e o P17 pediam metade do
  aço do TQS nos lances altos).
- Mantido diferente do TQS por decisão do Eng. Rodrigo: momento médio da RPU = total ÷ largura (D-3011).

**Oráculos:** contas à mão nos testes (viga com molas nas pontas, partes de inércia, equilíbrio) e leituras do TQS (RPU-DAT, .GRE e
superelemento). As expectativas de `test_hiperestatico_inercia_d1231.py` e `test_hiper_secao_da_faixa_d2931.py` mudaram pela leitura mais ampla da D-2665
(aceite do Eng. Rodrigo em 25/12/2026).
Revisão independente: um erro corrigido (dois pilares quase encostados na mesma viga).

**Placar das RPUs (204 em 8 pavimentos; na meta e mediana da diferença):** primeira medida deste PR → código final, com os #2335, #2337 e #2339
(o #2339 lê a excentricidade gravada pelo TQS): área 175 → 185 (0,0 %), inércia 171 → 175 (0,0 %), P(t = 0) e P∞ 201 (1,2 %), excentricidade 182 (0,0 %),
M de peso próprio 36 → 67 (9,2 → 7,6 %), M quase permanente 42 → 40 (9,8 → 9,4 %), hiperestático 27 → 56 (11,2 → 8,8 %), tensões QP 46 → 52 (9,4 %),
frequentes 42 → 49 (9,5 %) e no ato 32 → 31 (9,6 %), passiva 7 de 198 (35,5 %).

**Classificação do que fica fora**
- Momentos e tensões: regra da média (D-3011) e malha. Com a média do TQS, o peso próprio fica a 3,6 % no TÉRREO e na GARAGEM e a 5,2 % no LAZER, mas a
  9 a 11 % nos pavimentos-tipo: ali a regra da média explica só uma parte, e o resto é a malha das faixas maciças (VI.11b2c12).
- Passiva: o TQS desconta a protensão da mínima e a limita a 0,05 %·Ac; o Estructo usa a mínima da Tabela 19.1 da NBR 6118 (a favor da segurança).
- Área e inércia em 29 das 204: RPUs junto do maciço de borda ou sobre a viga larga, em que o TQS soma só as nervuras inteiras da faixa e o
  Estructo mede o concreto cortado (até 15 %; 27 % na RPU 4 do TÉRREO, sobre a viga de 1,22 m); e RPUs cuja largura no resultado do TQS não é
  mais a do editor (RPUs 6 e 10: 3,74 m contra 6,67 e 4,16 m), em que a área por metro é igual.

**Pilares do pavimento-tipo na grelha (peso próprio, 21 pilares, contra o .GRE do TQS com a mesma inércia):** diferença média de 4,1 % para 3,6 %;
P1 e P17 7 % abaixo, P6 e P16 9 % acima (VI.11b2c12).

**Placar das vigas e da obra inteira:** na meta, main de 24/12 → este PR com a main de 25/12 e os #2337 e #2339 juntos. Entre parênteses, a diferença média.
- Esforços 1.776 → 2.289 de 3.782 (17,1 → 11,4 %); reações 300 → 415 de 1.104 (39,0 → 27,7 %); aço 219 → 247 de 543 (15,4 → 14,0 %); γz 4 de 4.
- Contra a rodada só do #2335 (esforços 1.949 de 3.798, reações 304, aço 230) também sobe nas três.
- Vigas da TELHADO que recebem protensão: a V901 fica 3 % do Mk+ do TQS, mas o cortante no P1 não (120 × 263 kN), nem a reação mínima da V902 e da
  V911 (picos do TQS num pedaço de 0,10 m junto do pilar). É a posição das linhas da malha (VI.11b2c12).
- V233 do TÉRREO: batia com o TQS (199 × 198 kN·m) porque a grelha pendurava nela a laje da rampa; o .GRE do TQS separa a V8002 da V233, como a D-2998
  (#2339), e os nós ficaram iguais. O que falta de momento nela (81 × 198) segue com a VI.11h6.

**Outras obras-padrão:** TRANS-5, TRANS-16, LAJES, 5V, CARGAS-16B e 19V sem nenhuma linha a menos na meta; 5VI ganha 3 (692 de 692 esforços). OBRA-4
(contra 24/12, com o que já entrou na main): esforços 2.371 → 2.765 de 4.397, reações 442 → 527 de 1.112, aço 24 → 34 de 54, equilíbrio 4 → 10 de 10.

**Conferência depois do #2339 (25/12, 11h):** na OBRA-8 as faixas divididas nas bordas dos furos (D-3013 e D-3017), a célula rente à borda (D-3015) e a
linha que atravessa o pilar em laje maciça (D-3016) davam uma malha que o TQS não tem no Modelo IV: 62 esforços e 6 reações a menos na meta. As quatro
foram lidas na OBRA-7 (Modelo VI) e agora valem só lá; a D-3016 segue no IV na nervurada, como no FOR0008M.GRE. A grelha da OBRA-7 não muda em nenhuma planta.
Contra a main com o #2339: OBRA-8 esforços 3.306 → 3.324 de 5.298 e reações 535 → 534 de 1.112; OBRA-4 esforços 3.306 → 3.324 e reações 535 → 535.
Carga por área das lajes da OBRA-7 com a partição dos furos: não falta (D-3123).

**Pendências:** VI.11b2c12 (malha da grelha nas faixas maciças) e VI.11b2c13 (lajes sem RPU do Modelo VI pela grelha reduzida). Reprocessar
edifícios com RPU no Modelo VI, nervurada com passo diferente da fôrma ou faixa maciça larga, viga apoiada em pilar fora do eixo, RPUs importadas do TQS, ponta livre
da laje além da viga, furos nas faixas sem cubetas ou ao lado delas, faixa sem cubetas ao longo de viga de borda laje em pilar no qual uma viga acaba, Modelo VI com pilar
menor nascendo sobre outro e pilares retangulares com λ entre 35 e 90 (o aço pode subir).
