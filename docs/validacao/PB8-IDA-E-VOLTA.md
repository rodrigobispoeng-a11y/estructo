# PB.8 — ida e volta Estructo ↔ TQS sem diferença fora do balanço (06/12/2026)

Gate da fila T.13 (ponte completa e sem perda, `PONTE-TQS-SEM-PERDA.md`, princípio 3). Rodadas no TQS V26.8.42 do
notebook, em segundo plano (`tools/tqs_ponte/janelas.py`), gravando só em edifícios `C:\TQS\EST-PB8-…`. A obra real
fica no material privado do notebook; aqui ela é a OBRA-1 (o repositório é público).

## Como se mede

`tools/tqs_ponte/rodada_pb8.py`:

- `preparar` grava o original, a ida e o balanço;
- a montagem e o processamento global rodam no TQS;
- `ler_do_tqs` gera o `volta.json`;
- `conferir` faz a fusão de três vias ida × TQS × original (`estructo/tqs/atualizar_original.py`).

CONFERE quando a diferença é vazia e não há conflito. O balanço é a lista de avisos da ida, em três classes:

- «ficou»: o elemento ficou no Estructo;
- «diferente»: foi representado de outro jeito;
- «a dar no TQS»: foi com um valor que o Estructo não tinha.

## Resultado

| Caso | Edifício no TQS | Lote | Conferência | Balanço (a dar / diferente / ficou) |
|---|---|---|---|---|
| Edifício-modelo (`tools/exemplo_3d.py`) | EST-PB8-MODELO5 (rodada 10) | até o fim | CONFERE: 0 alterados, 0 criados, 0 apagados, 0 conflitos | 3 / 8 / 15 |
| OBRA-1 (obra real importada do TQS) | EST-PB8-OBRA-1L (rodada 11) | até o fim, sem ERROS.TXT | CONFERE: 0 alterados, 0 criados, 0 apagados, 0 conflitos | 24 / 18 / 5 |

Na rodada 11, o preparar do modelo deu o mesmo balanço da rodada 10, linha a linha.

### Regressão com as três obras do aceite T.10 (pedido do Eng. Rodrigo, 06/12, PR #1055)

| Caso | Edifício no TQS | Lote | Conferência | Balanço (a dar / diferente / ficou) |
|---|---|---|---|---|
| Edifício-modelo | EST-PB8-MODELO6 | até o fim | CONFERE | 3 / 8 / 15 |
| OBRA-1 | EST-PB8-OBRA-1M | até o fim | CONFERE | 24 / 18 / 5 |
| OBRA-2 | EST-PB8-OBRA-2C | até o fim | CONFERE | 17 / 17 / 1 (carga em pilar que nasce em viga) |
| OBRA-3 | EST-PB8-OBRA-3C | para na 03-COBERTURA | NÃO CONFERE | 22 / 22 / 5 (cargas em pilar que nasce em viga) |

O que as obras 2 e 3 trouxeram:

- **Canto de duas vigas iguais fora de pilar** (D-1179): vai ligado como cruzamento. O TQS aceita, e o LDF sai com «C», igual ao original.
- **Cargas em trecho**: são comparadas como função ao longo da viga, por caso, com soma por pedaço e tolerância de arredondamento do LDF. Isso resolve duas cargas no mesmo trecho e o arredondamento de 0,666 para 0,67.
- **Nó de viga em pilar que morre na planta**: vai como «apoia em pilar».

A OBRA-3 continua aberta. O processamento do TQS perde o nó da V304 no P103: o LDF sai sem «10P103», e a extração para. Isso acontece quando a V310, em outro ponto da planta, tem seção por trecho, e o anel V204 × V208 da planta de baixo está fechado.

- No modelo, o nó existe, e o plano da montagem é idêntico com ou sem o trecho.
- Marcar o nó como «apoia em pilar» não muda o resultado.
- Sem a seção por trecho da V310, o lote vai até o fim e só resta a diferença de comparação da V902 (trechos de 0,0225 sobrepostos).

As duas pendências vão para a fila PB.8b.

As caixas de erro do lote foram fechadas pelo vigia e não param o lote. São as de sempre: «Processo não criado» de executável auxiliar ausente na instalação, no FCARPIL e no PESPLER.

### O que ficou no Estructo na OBRA-1 (balanço «ficou»)

1. Bloco B18: pilar poligonal P18 sob o bloco girado 30°. O «pilar» da fundação pela caixa (D-1116) não coincide com o L de cima.
2. e 3. Cargas no ponto dos pilares P801 e P802, que nascem em viga. O TQS pendura a carga no nó da viga.
4. Laje L102: o contorno tem uma lasca de 3,9° junto ao chanfro do P24.
5. Laje L203: o contorno tem um vértice repetido.

## Peças que derrubavam a extração de fôrmas (FXEXTME) e o que foi feito (D-1177, D-1178)

Cada peça foi isolada tirando um elemento por vez (`rodada_pb8.py variante`), como nas PB.7 e PB.7b.

- **Pé-direito** (D-1177): vai pelas cotas. A planta mais baixa vai com 0, as outras com a distância até a última repetição da de baixo.
- **Vazio de nervurada que invade viga**: fica fora.
- **Fôrma sem par no catálogo**: vai com a capa e a altura que o TQS grava.
- **Muro sem apoio na planta**: fica no Estructo.
- **Encontro de vigas**: o teste usa a seção real do pilar, não o círculo que a envolve.
- **Pilar poligonal**: o polígono retangular vai como R, e a seção poligonal nova zera o ângulo herdado.
- **Carga no ponto de um pilar que nasce em viga**: fica no Estructo.
- **Carga de pilar importada do LDF**: vai num ponto dentro da seção (pilar em L).
- **Bloco girado sob pilar poligonal**: fica no Estructo. A caixa do pilar fictício é zerada em cada fundação.
- **Lajes em balanço**: os bordos livres vão como contorno auxiliar (`CreateSlabContour(x1, y1, x2, y2)`), com `DoIntersections` antes das lajes.
  - O bordo dentro ou na face de um pilar fecha pelo pilar.
  - Se a laje não nascer, os contornos dela são apagados, e os furos e as cargas dentro dela não vão.
- **Laje de contorno não simples ou com lasca abaixo de 5°**: fica no Estructo.

## Perdas corrigidas, sem parada do lote

- **DFS da fundação**: vai no `ColumnDetailing.baseRecess` da fundação e dos pilares que nascem nela. O `foundationsTopFaceRecess` é dado atual global e não fica no objeto. O LDF agora sai igual ao original: «P80xx … DFS 60», «P20 … HFUN 70 DFS 60».
- **Carga em trecho partida em nó de eixo reto**: agora vai numa reta só. Partida, o TQS perdia o pedaço de 7 cm junto ao pilar.
- **Carga em trecho cortada no pilar**: é juntada nos três lados da fusão.

## PB.8b (07/12/2026, PR #1060)

| Caso | Edifício no TQS | Lote | Conferência | Balanço (a dar / diferente / ficou) |
|---|---|---|---|---|
| Edifício-modelo | EST-PB8B-MODELO7 | até o fim | CONFERE | 3 / 8 / 15 |
| OBRA-1 | EST-PB8B-OBRA-1Q | até o fim | CONFERE | 27 / 21 / 4 |
| OBRA-2 | EST-PB8B-OBRA-2E | até o fim | CONFERE | 17 / 17 / 1 |
| OBRA-3 | EST-PB8B-OBRA-3F | até o fim | CONFERE | 22 / 23 / 5 |

- **OBRA-3, V304 × P103** (D-1250, D-1253): o lote perdia o nó quando três coisas se juntavam: o P103 nasce no P2 com o
  centro 3 cm fora do eixo dele, a V304 passa pelo P103 e a V310 tem 40 cm ou menos na mesma planta. Variantes isolaram
  o caso; ordem trechos→nós, «pode nascer fora do piso fundação», inserção intermediária e P2 alargado não mudam nada.
  O pilar que nasce em pilar até 5 cm fora do eixo vai ao TQS no eixo; no Estructo fica onde está (decisão do Eng.
  Rodrigo, 07/12). O LDF da 03-COBERTURA sai com «10P103», igual ao original.
- **V902**: a comparação da carga em trecho pula os pedaços sobre os pilares (o TQS corta a linear na face).
- **B18** (D-1251, D-1117): o bloco de 3 estacas girado 30° sob o L do P18 vai como o mesmo bloco a 270° (arranjo
  simétrico), com pilar fictício pela caixa do L (40 × 30), igual ao original. O triângulo vai no modo 1 (distâncias
  fornecidas) com a DisF medida pelo contorno; a importação lê o lado do SX quando o SY não fecha com a DisF (B11/B18:
  SX 100,17, DisF 35). A seção do pilar vai sempre no `FoundationData`.
- **TOR/FLE/COMPAT/DFT** (D-1252): importados do LDF e levados na ida (`BeamInertia`, `detailable` 2, `COLUMNUSE_COMPAT`,
  `ColumnDetailing.topRecess`); os LDF das OBRA-1 e OBRA-2 saem iguais ao original nessas palavras.
- **Cortina integrada em CAA III** (D-1176): o dimensionamento passa os cobrimentos da CAA ao motor.
- **Lasca da L102 e vértice repetido da L203**: vêm do contorno do próprio TQS; ficam no Estructo.
- **Carga em pilar que nasce em viga** (OBRA-1 P801/P802, OBRA-2 P108): fica no Estructo, com aviso (D-1178).

## PB.8c (07/12/2026): linhas de fundação do LDF iguais às do original (D-1254)

Medido com `tools/tqs_ponte/linhas_ldf.py` (original × ida, fundações e pilares que nascem nelas, token a token).

| Caso | Edifício no TQS | Lote | Conferência | Balanço (a dar / diferente / ficou) | Fundações com linha diferente |
|---|---|---|---|---|---|
| Edifício-modelo | EST-PB8C2-MODELO | até o fim | CONFERE | 3 / 8 / 15 | 0 de 11 (contra a rodada 1) |
| OBRA-1 | EST-PB8C2-OBRA-1 | até o fim | CONFERE | 16 / 25 / 4 | 1 de 27 (nó do bloco de 4 pilares) |
| OBRA-2 | EST-PB8C2-OBRA-2 | até o fim | CONFERE | 17 / 17 / 1 | 0 de 48 |
| OBRA-3 | EST-PB8C2-OBRA-3 | até o fim | CONFERE | 22 / 23 / 5 | 0 de 28 |

Antes (rodadas EST-PB8B): 29 de 30 fundações diferentes na OBRA-1, 48 de 48 na OBRA-2 e 28 de 28 na OBRA-3.

- **ANG**: a importação começa a busca do giro do arranjo pelo ângulo do LDF (ANG; no bloco poligonal, o 17º número
  depois de FUNDACAO); o bloco simétrico a 90/180/270/360° volta no mesmo ângulo.
- **Pilar fictício** (números 1 a 3 depois de FUNDACAO): o TQS guarda o B × H da seção do pilar nos eixos dele, mesmo
  sem fictício, e não o refaz quando o pilar muda. O lido fica em `dados_tqs` do bloco e da sapata e volta como estava;
  o elemento do Estructo vai com o B × H do pilar.
- **EMCONTSOL**: `foundationColumnData.columnExposure = 1` antes do `CreateFoundation` (hipótese confirmada).
- **SY do triângulo**: o lido volta enquanto o espaçamento for o lido (B11/B18: SX 100,17, SY 86,60).
- **Bloco excêntrico** (B4, B12, B19, B30 retangulares e B18 triangular): vai inserido no centro das estacas, com pilar
  fictício; o TQS amarra o nó da fundação no pilar que nasce nela e o LDF sai igual ao original (BASE 23,126/36,735 no
  B4; polígono do B18 no lugar, antes 3,71 cm deslocado).
- **Título do pilar** (PB1, PB5, BC1…): guardado na importação (`Pilar.titulo_tqs`) e devolvido em todas as plantas.

Ainda difere, sem mudar a geometria: o bloco de 4 pilares amarra no nó do P20 (o original, no do P25; mesmo canto do
bloco, BASE compensado) e a ordem dos RP na GEOMETRIA; a numeração 89xx das fundações dos pilares P9xx (o TQS numera em
sequência); os números dos nós.

## PB.8d (07/12/2026): treliçadas, número e nó das fundações (D-1255)

| Caso | Edifício no TQS | Lote | Conferência | Fundações com linha diferente | Treliçadas |
|---|---|---|---|---|---|
| Edifício-modelo | EST-PB8D2-MODELO | até o fim | CONFERE | 0 de 11 (números 8000 + pilar) | — |
| OBRA-1 | EST-PB8D2-OBRA-1 | até o fim | CONFERE | 0 de 27 (números e bloco de 4 pilares iguais) | 14 iguais (antes maciças) |
| OBRA-2 | EST-PB8D2-OBRA-2 | até o fim | CONFERE | 0 de 48 (P8116 'BB5' igual) | 17 iguais (antes maciças) |
| OBRA-3 | EST-PB8D4-OBRA-3 | até o fim | CONFERE | 0 de 28 (P8901/P8902 iguais) | 22 iguais (antes maciças) |

- **Treliçadas**: voltam com os VNERV lidos, o enchimento do ENCHTRE.DAT da obra («EPS Unidirecional» H12/40/100 e
  H16/40/100) e a linha TRELICADA como estava; NERV, TRELICADA e número de VNERV iguais ao original (só o arredondamento
  da 7ª casa nos VNERV; VNERV a 270° vai a 90°, mesma posição).
- **Número da fundação**: o lido ou 8000 + o menor pilar; o TQS soma 8000 ao objectNumber (vai o número − 8000).
- **Bloco de 4 pilares**: os pilares criados na ordem dos RP do original; «P8020 '0003' … RP25 RP26 RP21 RP20», BASE
  15/20,5 (nó no P25), como o original.
- **OBRA-3**: com número fixo (renumerable 0) em qualquer fundação e treliçadas na obra, o FXEXTME da 03-COBERTURA
  parava e a V304 perdia o nó no P103 (bissecção O3-*); renumerable 1 passava do FXEXTME mas parava no FPORTRN. A
  fundação sob o pilar em que nasce outro (S2 sob o P2, onde nasce o P103) vai sem número; o TQS a numera P8002.
- **Ângulo do bloco**: com a PB.8c o bloco importado ficava no ANG do TQS e o detalhe do bloco de 1 estaca a 90°/270°
  girava 90° na prancha; agora fica no ângulo da busca (como antes) e a ida descreve o mesmo bloco no ANG lido.

## Fila PB.8b (fechada em 07/12/2026, acima)

- OBRA-3: V304 × P103 com a V310 de seção por trecho (o TQS perde o nó no lote); comparação da V902 (trechos sobrepostos).

- Origem da lasca da L102 e do vértice repetido da L203 na importação.
- Bloco sob pilar poligonal girado: conferir numa sonda a hipótese do original (bloco a 270°, fictício 40 × 30).
- TOR/FLE de viga, DFT de pilar, COMPAT e EMCONTSOL de pilar: o importador e a ida ainda não os levam.
- Treliçadas não retangulares vão como maciças.
- Carga em pilar que nasce em viga.
- Fora da ponte: a cortina integrada não calcula em CAA III (D-1176).
