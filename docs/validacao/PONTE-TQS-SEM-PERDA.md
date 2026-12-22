# Ponte Estructo ↔ TQS completa e sem perda — levantamento (05/12/2026)

Pedido do Eng. Rodrigo (05/12/2026, 16h05 Cuiabá): o edifício lançado no Estructo é processado no TQS e o do TQS é
lançado e processado no Estructo; a ponte é completa nos dois sentidos; um projeto criado e dimensionado no TQS pode
ser só detalhado e emitido no Estructo; **sem perda de dados e informações**.

Base: `main` 273620d (05/12), `estructo/tqs/*`, `tools/tqs_ponte/montar_no_tqs.py`, o diário das frentes Ponte TQS e
importação (Fase T), a API Python do TQS V26 (pacote `tqs-3.0.23`, `C:\TQSW\EXEC\Python`, lida só para saber o que
ela cria e lê) e uma medição: a ida do `Edificio-exemplo-completo.estr` (5 plantas, 12 pilares, 27 vigas, 20 lajes,
3 blocos, 8 sapatas, 1 muro, 1 viga alavanca, 1 escada, 1 abertura, 1 furo de viga) passada pelo plano de montagem.

## 1. Resumo

| Sentido | O que já funciona | O que falta para ficar completo |
|---|---|---|
| **A. Estructo → TQS** (lançar no Estructo, processar no TQS) | «Enviar ao TQS» grava a ida; `MONTAR-NO-TQS.bat` cria o edifício EST-… pela API V26 e processa em lote; «Conferir a montagem» e «Trazer do TQS» comparam. Plantas, pilares (ret., circ., poligonal), vigas, lajes maciças, nervuradas, treliçadas (0°/90°), capitéis, vazios, cargas, fck por planta, vento e modelo IV vão. 6 rodadas reais (R1–R6). | Fundações, muro, escada, abertura e furo não vão; casos de carga do usuário viram só permanente/variável; fck de pilares e fundações, CAA e cobrimentos não vão; viga com seção por trecho, viga e pilar inclinados vão simplificados. Na medição: **26 avisos**, 15 elementos fora. |
| **B. TQS → Estructo** (lançar no TQS, processar no Estructo) | «Importar do TQS» monta o edifício pelos LDF (cotas pela listagem, TABCAR), blocos e sapatas, escadas pelos DFS, PAX, desnível por trecho, molas G7; o edifício de conferência processa no global sem erro. «Comparar resultados» lê vigas, pilares, blocos, equilíbrio e a grelha (RSX). | Materiais, CAA, cobrimentos, vento, desaprumo, casos adicionais e combinações do TQS não são lidos (fck é digitado na importação); FIC/PF, PAX sem sentido e escada sem DFS caem; o edifício que volta do TQS é um edifício novo, não atualiza o original. |
| **C. Dimensionado no TQS → emitido no Estructo** | Fase T: T.1–T.9 e T.5/T.8 mesclados (armadura pelos DWG nativos de vigas, pilares, blocos de 2–4 estacas, sapatas, lajes; reserva pelo DXF como desenho; tabela conferida; emissão sem marca TQS). | É a **T.10** (aceite do G11T, em andamento em obras reais do escritório). Achados dela: lajes ARP/ARN sem sufixo H/V não são lidas; pilares sem DWG entram só como desenho; pilares com DWG sem estribo num lance; numa das obras, a maioria dos pilares sem desenho. Esta frente não duplica: a fila da Frente 9 continua dona disso. |

## 2. Sentido A — o que se perde hoje na ida (Estructo → TQS)

Medido: `ida.pacote` + `montar_no_tqs.plano` no edifício-modelo completo. «API» = existe no pacote do TQS V26 o que
falta para levar o dado (lido no código do pacote; não rodado ainda).

| # | Dado do Estructo | Hoje | API do TQS V26 | Onde no código |
|---|---|---|---|---|
| A1 | Blocos sobre estacas, sapatas, estacas | fora (3 blocos, 8 sapatas no modelo) | sim: `CreateFoundation` + `FoundationData` (sapata: base, colar, h, h0, excentricidades; bloco: dimensões, nº de estacas, formato, diâmetro, distâncias) | `ida.FORA_DA_FATIA` |
| A2 | Viga alavanca | fora | viga na planta da fundação (a confirmar) | idem |
| A3 | Casos de carga do usuário (nome, natureza, γf, ψ) | somados no permanente/variável do caso 1 | sim: `Loads.CreateLoad`/`SetLoad` com caso adicional (`icasadi`, γf, ψ0, ψ1, ψ2) | `montar._soma` |
| A4 | fck de pilares e de fundações; CAA; cobrimentos | só o fck por planta | sim: `Materials.columnConcreteStrength`, `foundationConcreteStrength`, `environmentalClass`; `Covers` (viga, pilar, fundação, laje sup./inf.) | `montar` l. 335–340 |
| A5 | Carga pontual FX, FY, MX, MY | só FZ | a confirmar (`ConcentratedLoad`) | `montar.plano` |
| A6 | Carga por área numa região | não lançada | sim: `CreateAreaDistributedLoad(polígono)` | `montar.plano` |
| A7 | Carga em trecho de viga | PB.5: carga linear do TQS (`TPLOAD_CARLIN`) sobre o eixo, partida nos vértices; volta pela DIP do LDF | sim: `CreateLinearyDistributedLoad` (não há carga parcial de viga) | `montar._viga_pb5` |
| A8 | Carga por área com 3 casas em tf/m² (0,102 → 0,10: −2 %) | arredondada, com aviso | o valor entra em double (`SetMainLoad`); conferir se o TQS guarda 2 casas ou se é só a listagem (D-1110) | `montar.plano` |
| A9 | Seção e desnível por trecho de viga | PB.5: geometria própria por trecho do TQS (nós das interseções incluídos); volta pelo perfil ao longo do eixo | sim: `Beam.SetSegmentBeamGeometryDefined`/`GetSegmentBeamGeometry` (a `VariableSection` é mísula, só 3D) | `montar._trechos`, `atualizar_original._viga_pb5` |
| A10 | Viga inclinada; pilar inclinado | PB.5: rampa horizontal com o DFS do início (a API não cria viga inclinada; DFS do fim na seção variável, só 3D; D-1172); pilar inclinado com uma seção por planta no ponto do nível (`columnSloped`) | rampa: não; pilar: sim (`columnSloped`, `ColumnCreateSection`) | `ida._pilar`, `montar.trechos_do_pilar` |
| A11 | Abertura em laje (1 no Térreo) | PB.5: furo de laje do TQS (Shaft); volta pelo BURACO do LDF como abertura | sim: `CreateSlabOpening(polig, 0, 0)` | `ida._aberturas`, `importar_ldf._lajes` |
| A12 | Furo em viga (1 no Tipo) | PB.5: furo pelo centro no eixo, rebaixo do topo; volta na PB.5b (formato no LDF a ler na rodada) | sim: `CreateBeamOpening` (classe `BeamOpening` do pacote 3.0.23 consertada na montagem) | `ida._furos_viga`, `montar._furo_viga` |
| A13 | Escada | PB.6: metade da carga em cada ponta (D-114) na viga de apoio ou na planta/PAX; o lance fica no Estructo | a API V26 não cria laje inclinada (`CreateSlab` fixa iescada = 0, sem cota por vértice) | `ida._escadas` (D-1174) |
| A14 | Muro e cortina, empuxo | PB.7 (D-1175): muro → viga-cortina (simulatesCurtain, contato com o solo) + carga de empuxo por par de plantas no caso EMPU; cortina → viga de coroamento | base do muro, estacas, tirantes, reações das lajes da cortina (PB.7b) ficam no Estructo | idem |
| A15 | Treliçada fora de 0°/90° ou não retangular; vazio que toca pilar | sai maciça / fica fora (2 vazios no modelo) | o TQS recusa fôrma sobre pilar: diferença de modelo, não perda | `ida._trelicada`, `_vazios_fora_dos_pilares` |
| A16 | Laje cruzada por viga | dividida e renomeada (L7–L9 no modelo) | regra do TQS | `ida._com_lajes_divididas` |
| A18 | Laje sobre base elástica (BEL) | BE.2 (D-2093): «Laje sobre base elástica» com as molas Tz, Tx, Ty por nó (tf/m); kv do Estructo (digitado, pela σadm ou pelo NSPT) vai como kv × espaçamento² da malha; volta pelo BEL do LDF como mola por nó | sim: `Slab.slabGrid` (`elstBase`, `elstBaseTzSpring`, `elstBaseTxSpring`, `elstBaseTySpring`; TQSModel 2.1.7) | `ida._base_elastica`, `montar._base_elastica` |
| A17 | Combinações e critérios de dimensionamento | vêm do modelo padrão do TQS | em parte (`Loads`, `Model`) | D-658 |

O que é do Estructo e o TQS não precisa (armaduras, detalhes, pranchas, edições) não vai e não se perde: a ida
trabalha numa cópia; o modelo do usuário não muda.

## 3. Sentido B — o que se perde hoje na volta (TQS → Estructo)

| # | Dado do TQS | Hoje | Como fechar |
|---|---|---|---|
| B1 | fck por elemento, CAA, cobrimentos | fck único digitado na importação; o resto não é lido | ler pela API (`Materials`, `Covers`) num script de leitura que roda na máquina do TQS ao lado do `montar_no_tqs.py`, gravando um `volta.json` |
| B2 | Vento (V0, S1, S2, S3, Ca), desaprumo, modelo IV/VI, 2ª ordem | não lidos | idem (`WindLoads.GetWindLoadParametersNBR`, `Loads.outOfPlumbCases`, `Model`) |
| B3 | Casos adicionais de carga (usuário, empuxo) | só os casos 3 e 4 do LDF | casos adicionais pela API (`GetAdditionalCasesNumber`, `GetLoad`) e pelos casos do LDF |
| B4 | Pilar fictício (PF), viga fictícia (FIC), pilar «MOR FICTICIO» | PB.6: FIC/PF gerados pelo TQS não entram, a escada apoia na viga real; «FICTICIO» → `Pilar.ficticio` | `ColumnDetailing.isFictitious`; a API não tem viga fictícia (D-1174) |
| B5 | Elementos em PAX sem sentido conhecido; escada sem DFS dos cantos | PB.6: rebaixo do PAX lido pela API (`GetAuxiliaryFloorUnderneath`); na ida o nível auxiliar vai como rebaixo no nível da planta (PAX gravado pela API derruba o FXEXTME; rodada EST-PB6E confere); PAX negativo e escada sem DFS seguem fora, com aviso | D-1174 |
| B6 | Desnível diferente nos nós do meio da viga | ficam o do início e o do fim | `BeamNode` |
| B7 | Identidade: edifício que saiu do Estructo e voltou do TQS | vira outro edifício; «Conferir a montagem» só compara | volta como ATUALIZAÇÃO: casar elemento a elemento pelo nome/posição (ida guarda o id do Estructo), aplicar só as diferenças por comando de domínio (um Ctrl+Z) e manter tudo o que só o Estructo tem |
| B8 | Muros, reservatórios (EE), empuxo | PB.7: «CORTINA» do LDF → `Viga.simula_cortina`; viga-cortina pareada com o muro/cortina na volta; cargas de empuxo lidas pela API (pontos e plantas, sem valor: a API não lê) | reservatórios a medir numa obra que tenha |

## 4. Princípio para «sem perda»

1. Tudo que a API do TQS aceita vai e volta; o que um lado não representa fica guardado no lado de origem e é
   listado no **balanço da ponte** (por elemento, «foi», «foi diferente», «ficou»), nunca descartado em silêncio.
2. A volta de um edifício que saiu do Estructo **atualiza** o original (B7) em vez de criar outro.
3. Prova: **ida e volta** do edifício-modelo completo (Estructo → TQS → Estructo) com zero diferenças fora do balanço,
   e uma obra real do TQS (TQS → Estructo → TQS) idem. Cada fatia reduz o balanço medido.

## 5. Fila priorizada (cada fatia = um PR, com a rodada no TQS quando mexer na montagem; ROADMAP T.13)

| Fatia | Conteúdo | Fecha |
|---|---|---|
| **PB.1** (feito, falta a rodada) | Critérios e cargas sem perda na ida: fck de pilares e fundações, CAA e cobrimentos (`Materials`, `Covers`); casos de carga do usuário como casos adicionais do TQS com γf e ψ (`Loads`); FX/FY/MX/MY da pontual; carga por área em região, cobertura e reservatório (aviso da parte fora de laje) | A3, A4, A5, A6 (A8 segue na D-1110) |
| PB.2 | (feito, falta a rodada) Fundações na ida: sapatas e blocos sobre estacas pelo `FoundationData`; viga alavanca como viga (D-1116, D-1117); sapata corrida e base não retangular avisam | A1, A2 |
| PB.3 | (feito, falta a rodada) Leitura do TQS pela API (`volta.json`, D-1118): materiais, CAA, cobrimentos, vento, desaprumo, casos adicionais; «Importar do TQS» usa o arquivo quando existir | B1, B2, B3 |
| PB.4 | (feito, falta a rodada, D-1119) Volta como atualização do edifício original (casar pelos ids gravados na ida; diferenças por comando de domínio) | B7 |
| PB.5 | Geometria sem simplificação na ida: seção e DFS por trecho (`VariableSection`), abertura em laje, furo em viga, carga em trecho, viga e pilar inclinados | A7, A9–A12 |
| PB.6 | FIC/PF, PAX e escadas nos dois sentidos | A13, B4–B6 |
| PB.7 | Muros, cortinas e empuxo nos dois sentidos | A14, B8 |
| PB.8 [validação] | Ida e volta do edifício-modelo completo e de uma obra real sem diferença fora do balanço | gate |

O sentido C segue pela Frente 9 (T.10 e a fila da reserva), sem fatia nova aqui.

## 6. Dúvidas (faixa D-1110..D-1119)

- D-1110: carga por área com mais de 2 casas em tf/m² (aberta).
- D-1111: caso de grelha dos casos do usuário (hipótese: 1 + k).
- D-1112: CAA e cobrimentos no TQS (hipótese de mapeamento).
- D-1113: sinal de FX, FY, MX e MY (hipótese: o do Estructo, D-462).
- D-1114: número do piso nas variações do fck dos pilares (hipótese: de 0, repetição = piso).
- D-1115: carga por área fora de laje (no TQS só a laje recebe; fica no aviso).
- D-1119: volta como atualização do original (fusão de três vias ida × TQS × original; hipótese).
