# CT-D4 — fechamento (05 e 06/12/2026)

Referência: TQS V26.8.42. Roteiro: `ROTEIRO-CT-D4-EDIFICIO-UNICO.md`. Os números absolutos do TQS ficam fora do
repositório (pacotes R4g e R4h na pasta privada do notebook, `privado-tqs\R4g-CT-D4` e `R4h-CT-D4`). Aqui só vão
razões Estructo/TQS (E/T) e conclusões. Diferenças viram achados com hipótese: o oráculo e as tolerâncias não mudam.

## 1. Rodadas

| Rodada | Edifício no TQS | Estructo | Dentro / fora (vigas + pilares) |
|---|---|---|---|
| R4f (30/11) | EST-CT-D4-P2 (parte 2: capitéis de 2,40, sem vento) | main b87dff70, 3 critérios em 1 | 1079 / 1261 |
| R4g (05/12) | o mesmo | main 6ae2de59 (#887 trecho rígido e borda por padrão, #921) | 1115 / 1229 |
| R4g fase B | EST-CT-D4-P3-R4G (parte 3: treliçadas e PavPlus) | o mesmo | 1109 / 1235 (com vento) |
| R4h (06/12) | EST-CT-D4-ROTEIRO (`--parte2 --parte3 --blocos-trelicada --roteiro`, vento e desaprumo) | #946 + #951 | 1128 / 1216 |

Equilíbrio ΣFZ por caso: 0,99 a 1,01 em todas (R4h: total +0,16 %, PP +0,76 %, permanente −1,24 %, variável −0,50 %).

## 2. Itens do roteiro

| Item (roteiro) | Resultado | Estado |
|---|---|---|
| 5.1 Laje lisa, P7–P9 sem viga (D-94, D-97, D-186) | O TQS liga o pilar sem viga por um nó no centroide, com barras rígidas e ponta plastificada; o Estructo faz o mesmo desde o K.3d5 (#858–#885). Momentos do lance 1: 1,0 a 1,1×; N 0,97 a 1,02 | Fechado (D-1070, D-1071) |
| 5.2 Capitéis da nervurada (D-99) | No capitel, o TQS usa a malha global do painel a cada 0,30 m, recortada pelo capitel, com barras de 0,30 de largura. Não arredonda 7,33 / 5,33 intervalos nem centra as linhas no capitel; no P9 deslocado as linhas seguem a malha. A primeira linha fora do capitel fica a 0,10 m da face. O Estructo segue a malha das nervuras (0,60) | Regra medida; fatia K.3d5n (abaixo) |
| 5.3 Escada (D-114, D-115) | A ida ainda não leva escadas (PB.6 da ponte) | Fica para a PB.6 |
| 5.4 Mz com vento (D-215) | Mz das bases nulo nos dois programas, em todos os pilares e ventos. P6 (parede) com vento a 90°/270°: MX E/T 0,976, mesmo sinal; cortante 1,01. Σ cortantes de vento iguais. Pilares 30 × 30: momento de base 5 a 12 % menor no Estructo | Fechado (convenção confirmada com valor não nulo de momento; Mz nulo nos dois) |
| D-191 γz e desaprumo | γz 1,175 × 1,171 (90°/270°) e 1,233 × 1,229 (0°/180°); desaprumo θa = 1/300 com momento E/T 0,99; o vento domina nas quatro direções nos dois | Fechado |
| 5.5 Blocos | Fora da rodada (opcional) | — |
| 5.6 Treliçada e PavPlus (D-95, D-96, D-190, D-268) | Treliçada pela ponte sem remendo: vigotas M+ dentro de 4 %, M− de 9 %, flecha 9 a 13 % menor no Estructo. PavPlus (com a fôrma do catálogo, #951): M+ e M− dentro de 4 a 10 %, flecha −0,42 × −0,37 cm. Treliçada bidirecional não existe no modelo (S.5b) | Fechado, menos a bidirecional (S.5b) |
| 5.7 Aberturas | Shafts iguais nos dois. Furos: o TQS para as nervuras antes da borda sem pôr nó; o Estructo põe pontas soltas (2 no Piso 1, 6 por abertura no Piso 2, 2 no Piso 3). Carga por piso E/T 0,996 a 1,015, salvo o Piso 2 (0,958 permanente, 0,956 variável) | Achado A4 |
| 5.7 Punção com furo (P8) | O TQS V26 não dá punção em lote (a verificação é interativa no editor de lajes). No Estructo o furo virava borda livre: corrigido (#965); u(C′) do P8 = 296,66 cm contra 317,29 nos P7/P9, igual à conta à mão (19.5.2) | Fechado pela conta à mão |

## 3. Achados que seguem (hipótese e próxima fatia)

| # | Achado | Hipótese | Próxima fatia |
|---|---|---|---|
| A1 | Malha da grelha no capitel (5.2) | Regra do TQS medida (D-1082) | Feita no critério `grelha_capitel_malha_tqs` (K.3d5n, #973). R4i (06/12, só o Estructo contra a R4h): +1 item (1129/1215); efeito pequeno, padrão fica 0 |
| A2 | Mx na base dos pilares de borda no lance 2: 1,24 a 1,56× | Não vem da malha do capitel (R4i: igual com e sem o critério). O «1,75×» do P7 L2 era da R4g; na R4h o P7 L2 dá 0,90 (1,04 com o critério) | Causa 1 achada (06/12, D-1083): ponta plastificada da laje maciça no G11 do pilar de borda, que o Estructo não punha. Com ela, lance 2 de 1,30–1,53 para 1,07–1,24 (lance 1 a 0,79–0,89). Resto: divisão do momento do nó entre os lances no pórtico. Resto medido no pórtico do TQS (06/12): carga da laje direto no nó do pilar no Piso 3/Tipo 0,5× do TQS, Mx transferido no Piso 2 1,30×, nó do Piso 2 gira metade; no EST-CT-D4-P2 os pilares do TQS são C25 (o Estructo usou C30). Causas da carga direta (06/12, D-1085 e D-1086): faixa e mola G11 com b tributário (0,20) contra 0,35 no TQS, e mola só com o lance de baixo no pilar que afina; com as regras do TQS ligadas, Piso 3 0,93 e Tipo 0,94 (critérios com padrão 0, aguardam o Eng. Rodrigo). Piso 2: faixa de borda tomava a face do pilar (corrigido, D-1087); momento no nó ainda 1,26× |
| A3 | P7–P9 lance 7: 4 ø10 × 4 ø16 / 4 ø12,5 do TQS | Momento mínimo ou κ do TQS numa combinação que a envoltória do Estructo não pega (D-1081) | Ler as combinações do TQS nesses lances |
| A4 | Piso 2: carga E/T 0,958; pontas soltas nas bordas dos furos | Medido (06/12, D-1084): o TQS carrega cerca de 202 m² equivalentes (não desconta furo e shaft e carrega a mais nos capitéis de 2,20/1,60); o Estructo, a área líquida (193 m²). A diferença está toda nos nós de pilar; na parte 2 fecha em 0,999 | Decidido: fica o Estructo (ok do Eng. Rodrigo) |
| A5 | V3 dos Pisos 1 e 2 | R4i: o Estructo fica abaixo do TQS (Mk− 0,93 a 0,95 no apoio central, Vk 0,99 a 1,00); o «3 a 7 % acima» da R4g não se repete na R4h; o critério do capitel baixa mais 1 a 2 % | Fechado como dentro da tolerância de 10 %; nas pontas do Piso 2, Vk 0,69 (ver A4) |
| A6 | Linha «Mk: maior diferença nos 13 pontos» fora em quase todas as vigas | Hipótese da envoltória: o TQS só tem combinações com carga cheia (mais vento); o Estructo tem 56, com permanente favorável e variável alternada. Os picos que dimensionam ficam a −16 % / +12 % | Separar no comparar a linha dos picos (dimensionantes) da linha dos mínimos e máximos opostos (informativa) |
| A7 | Vigas com vento: 980 fora | O TQS dimensiona as vigas pelo pórtico com vento; o Estructo, pela grelha das cargas verticais. A comparação justa é a R4g, sem vento | Nenhuma (hipótese diferente, registrada) |
| A8 | Treliçada com furo: flecha do TQS −22,6 cm × −2,4 cm do Estructo | No TQS as vigotas cortadas pelo furo ficam em balanço; no Estructo apoiam na borda do furo. O Estructo é o mais próximo da obra (vigota cortada se apoia no reforço do furo) | Nenhuma no Estructo; aviso no detalhamento da treliçada com furo |
| A9 | Estribo ø5 c/11 com longitudinal ø22 (P7/P9 L3) | φt < φℓ/4 admitido pela 18.4.3 com s reduzido; a norma pede o mesmo tipo de aço, e o ø5 é CA-60 com o ø22 CA-50 | Dúvida para a frente de pilares |
| A10 | P9 L4 e P10 L1–L4 | Os mesmos da R4f; P10 L5–L8 agora igual ao TQS (#921) | — |

## 4. Ferramentas

- `tools/edificio_teste_tqs.py --roteiro` (#946): as medidas do roteiro que faltavam.
- Rodadas no TQS em segundo plano (regra do Eng. Rodrigo, 05/12/2026 23h45 UTC): `tools/tqs_ponte/janelas.py` da
  ponte (#958, #964), que fecha as caixas «Processo não criado» do FCARPIL/PESPLER e minimiza sem roubar o foco.
