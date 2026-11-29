# P.6d4 — Caso comparativo da punção: Estructo × CalcPunc (29/11/2026)

Oráculo: o próprio CalcPunc (repositório `rodrigobispoeng-a11y/calcpunc`, commit fd8ae06, o mesmo trazido para
`estructo/puncao/calcpunc/`), rodado à parte por `python -m tools.puncao.comparativo_calcpunc <pasta do calcpunc>`.
Cada pilar foi digitado duas vezes, de forma independente: na calculadora isolada do Estructo (m, kN) e no app como o
engenheiro faria (cm, tf, altura útil «pelo cobrimento e pelas bitolas», a regra do app). Os casos M1 a M3 mandam ao
app a entrada que o modelo do Estructo montou (laje lisa 3 × 3 de `tests/test_puncao_do_modelo.caso`, 3 kN/m²).
O que o app devolveu está em `tests/dados/puncao_calcpunc/` (comprimido) e é o oráculo de
`tests/test_puncao_comparativo_calcpunc.py`; nunca se ajusta para o Estructo passar.

## Tolerâncias (D-494)

As da família, aceitas pelo Eng. Rodrigo em 13/11/2026 para o SapataCalc (seção 10 de
`docs/desenho/REFERENCIA-SAPATACALC.md`, D-149):

| Grandeza | Tolerância |
|---|---|
| Entrada montada (pilar, laje, d, ρ, cargas em tf, armadura, critérios) | igual (relativo 1e-9) |
| Contornos, τSd, τRd1, τRd2, τRd3, armadura, colapso progressivo, memorial em texto | igual (relativo 1e-9; o texto idêntico) |
| Linhas, s0, sr, alinhamentos, peças, posições (marca, bitola, quantidade, trechos, C) | exato |
| Ferros da planta, pilar, aberturas e forma dos croquis | ±0,1 cm |
| Indicação da borda livre | a mesma reta (o comprimento acompanha o desenho) |
| Quantidade de cada posição somada nas chamadas | exata |
| Cotas (valor e pontas) | ±0,1 cm, menos as diferenças da lista abaixo |
| Posição dos textos, fonte, camadas, tabela de aço, notas | não comparados (formato do Estructo) |

## Três camadas de comparação

- **A. Motor portado × app:** mesma entrada, mesmo resultado, mesmo memorial, mesmo detalhamento e, com as opções do
  Estructo desligadas, o mesmo DXF entidade a entidade (0,001 cm). Única diferença: o título com 4 mm no papel
  (regra de todo detalhe de armadura, 27/11/2026); no app, 3,2 mm.
- **B. Documento do editor × desenho do motor com as opções do Estructo:** sem perda (geometria ±0,1 cm, mesmos
  textos e cotas; os estribos tracejados, gravados em traços, juntados de volta).
- **C. Detalhe emitido × DXF do app:** só as regras do escritório de 22/11/2026 mudam o desenho:
  1. um croqui por posição (o app repete o croqui quando a posição aparece em duas faixas; o Estructo soma a
     quantidade numa chamada só, «12x8 N1» no lugar de duas «6x8 N1»);
  2. sem a cota da largura do estribo em planta (fica no croqui);
  3. a cadeia de cotas da faixa de canto pode ir para o canto simétrico e ganha as cotas de espaçamento (s0, sr)
     a mais, continuando a cadeia (opção que desvia as chamadas dos textos);
  4. o croqui do pente e do stud na camada de ferro (azul), não na de textos;
  5. chamada em 2 linhas («C=» ou a bitola do stud embaixo), Romans («–» e «·» viram «-»), nome e b/h do pilar só no
     título, marca da posição sobre cada faixa, sem tabela (sai da folha) e notas num nível desligado; a linha da
     borda livre acompanha a extensão do desenho (sem a cota da largura ela fica mais curta).

Testes provam que a comparação acusa: estribo deslocado 0,5 cm, chamada com quantidade errada, croqui do pente, pilar
circular, abertura ou borda livre ausentes e cota com o valor certo no lugar errado. Os casos do modelo também
conferem que o modelo, processado hoje, ainda monta a entrada que foi ao app.

## Resultado (12 casos, todos com armadura de punção)

| Caso | τSd em C′ (MPa), app / Estructo | τRd1 | linhas | posições (marca × quantidade × C cm) | o que muda de propósito no detalhe |
|---|---|---|---|---|---|
| C1-interno-fechado: Pilar interno 40 × 40, estribos fechados | 1,665 / 1,665 | 0,641 / 0,641 | 8 / 8 | N1 × 96 × 60, N2 × 24 × 106, N3 × 24 × 228, N4 × 16 × 75 | 1 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 1 cota(s) da faixa de canto em outro canto, simétrico (desvio dos textos); 1 cota(s) da largura do estribo em planta fora (ficam no croqui); 5 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| C2-borda-fechado: Pilar de borda 50 × 20 (borda livre em cima), estribos fechados | 2,155 / 2,155 | 0,641 / 0,641 | 12 / 12 | N1 × 108 × 56, N2 × 20 × 106, N3 × 20 × 156, N4 × 8 × 326, N5 × 8 × 119 | 1 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 1 cota(s) da faixa de canto em outro canto, simétrico (desvio dos textos); 2 cota(s) da largura do estribo em planta fora (ficam no croqui); 9 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| C3-canto-fechado: Pilar de canto 30 × 30 (bordas em cima e à esquerda), estribos fechados | 2,538 / 2,538 | 0,641 / 0,641 | 14 / 14 | N1 × 56 × 62, N2 × 12 × 106, N3 × 16 × 188, N4 × 4 × 141 | 1 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 1 cota(s) da largura do estribo em planta fora (ficam no croqui); 11 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| C4-interno-pente: Pilar interno 40 × 40, pente | 1,665 / 1,665 | 0,641 / 0,641 | 8 / 8 | N1 × 40 × 220 | 1 peça(s) do croqui do pente/stud passam da camada de textos do app para a de ferro |
| C5-interno-stud: Pilar interno 40 × 40, conectores tipo stud | 1,536 / 1,536 | 0,641 / 0,641 | 7 / 7 | N1 × 224 × 15 | 15 peça(s) do croqui do pente/stud passam da camada de textos do app para a de ferro |
| C6-L-interno: Pilar em L 60 × 60, abas de 20, reentrância NE, estribos fechados | 1,589 / 1,589 | 0,641 / 0,641 | 9 / 9 | N1 × 81 × 62, N2 × 36 × 58, N3 × 35 × 106, N4 × 28 × 105, N5 × 20 × 123, N6 × 20 × 86, N7 × 4 × 129 | 3 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 5 cota(s) da largura do estribo em planta fora (ficam no croqui); 6 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| C7-circular: Pilar circular Ø50 interno, estribos fechados | 1,764 / 1,764 | 0,641 / 0,641 | 9 / 9 | N1 × 25 × 247 | 1 peça(s) do croqui do pente/stud passam da camada de textos do app para a de ferro |
| C8-abertura: Pilar interno 40 × 40 com abertura 30 × 20 a 55 cm do centro em x, estribos fechados | 1,633 / 1,633 | 0,641 / 0,641 | 8 / 8 | N1 × 84 × 60, N2 × 24 × 106, N3 × 16 × 228, N4 × 8 × 151, N5 × 8 × 41, N6 × 16 × 75 | 1 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 1 cota(s) da faixa de canto em outro canto, simétrico (desvio dos textos); 1 cota(s) da largura do estribo em planta fora (ficam no croqui); 5 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| C9-colapso: Pilar interno 40 × 40 com a positiva Ø10 c/15 (colapso progressivo, 19.5.4), estribos fechados | 1,665 / 1,665 | 0,641 / 0,641 | 8 / 8 | N1 × 96 × 60, N2 × 24 × 106, N3 × 24 × 228, N4 × 16 × 75 | 1 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 1 cota(s) da faixa de canto em outro canto, simétrico (desvio dos textos); 1 cota(s) da largura do estribo em planta fora (ficam no croqui); 5 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| M1-modelo-P5: Modelo: laje lisa 3 × 3, pilar central P5 (40 × 30) | 1,038 / 1,038 | 0,429 / 0,429 | 8 / 8 | N1 × 32 × 70, N2 × 32 × 64, N3 × 24 × 106, N4 × 8 × 228, N5 × 8 × 218, N6 × 16 × 75 | 3 cota(s) da largura do estribo em planta fora (ficam no croqui); 5 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| M2-modelo-P2: Modelo: laje lisa 3 × 3, pilar de borda P2 | 0,768 / 0,768 | 0,429 / 0,429 | 4 / 4 | N1 × 14 × 94, N2 × 8 × 70, N3 × 8 × 78, N4 × 4 × 140, N5 × 8 × 35 | 1 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 3 cota(s) da largura do estribo em planta fora (ficam no croqui); 2 cota(s) de espaçamento a mais, continuando as cadeias das faixas |
| M3-modelo-P1: Modelo: laje lisa 3 × 3, pilar de canto P1 | 0,721 / 0,721 | 0,429 / 0,429 | 3 / 3 | N1 × 6 × 70, N2 × 5 × 94, N3 × 8 × 67, N4 × 4 × 77, N5 × 4 × 24 | 1 croqui(s) repetido(s) no app saem uma vez só no Estructo (um croqui por posição, chamadas da mesma posição somadas); 3 cota(s) da largura do estribo em planta fora (ficam no croqui); 1 cota(s) de espaçamento a mais, continuando as cadeias das faixas |

Fora do comparativo, porque o app não tem: pilares em U e em T (P.6d8, D-493) e girado (P.6d7, D-492). d e ρ pelo
negativo dimensionado e o colapso com a positiva do modelo esperam a laje lisa dimensionada (L.7c).

Capturas lado a lado e os DXF dos dois em `/mnt/project-files/estructo/puncao-p6d4/` (fora do repositório).
