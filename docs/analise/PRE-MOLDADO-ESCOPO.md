# Edifício pré-moldado: levantamento de escopo (24/12/2026)

Base da frente PRE (`docs/roadmap/49-pre.md`). Nada disto está implementado. Pergunta do Eng. Rodrigo de 23/12/2026: aproveitar a
interface atual do Estructo para um edifício pré-moldado.

**Resposta:** dá para aproveitar o modelador, o pórtico, os editores e a emissão. O que falta de verdade são três conceitos que o
programa não tem: a **peça** (o que a fábrica produz, diferente do trecho de cálculo), a **etapa construtiva** (o mesmo edifício
calculado várias vezes, com vínculos e cargas de cada momento) e a **situação transitória** (saque, transporte e içamento).

## 1. O que o TQS PREO faz e o que o Estructo já tem

| Tema | TQS PREO [1 a 9] | Estructo hoje | Fatia |
|---|---|---|---|
| Edifício | Tipo de estrutura «pré-moldado»; fck final, de saque/transporte e de levantamento; cobrimento próprio | Funcionalidade `pre_moldados` no catálogo do projeto, sem nada ligado a ela | PRE.3 |
| Peças | Viga cortada nos apoios com folga; engastamento e rebaixo do pilar; seções de catálogo (I, T, calha); capa e mesa de solidarização | Pilar, viga e catálogo de seções (retangular, T, L, circular; faltam I e calha); `rebaixo_base` no pilar | PRE.4 |
| Consolo | Objeto independente em pilar ou viga, em famílias; a consistência propõe consolo, mover a viga ou dente Gerber | Calculadora de consolo e almofada em PR aberto (P.12e1a, P.12e1b); lançamento na fila (P.12e1c) | PRE.5 |
| Ligação viga-pilar | Articulada, ou engaste parcial de 0 a 1 depois de solidarizada; peso próprio sempre articulado; apoio a 0,667 do consolo, por barra rígida | Fator de 0 a 1 por ponta de trecho, no pórtico e na grelha, já conferido com o TQS (AT.1 a AT.2c); igual em todos os casos de carga | PRE.6 |
| Estabilidade | γz ou P-Δ, também nas etapas, se houver vento nelas | γz, FAVt e P-Δ da estrutura final | PRE.7 |
| Laje alveolar | Painéis distribuídos na laje, capa, apoio e recorte | Lajes unidirecionais por nervura; sem painel | PRE.8 |
| Etapas | Tabela de regiões × etapas (até que piso monta e até que piso solidariza); cada etapa é um modelo; o aço sai da envoltória | Etapas só nos muros (S.7g) | PRE.9, PRE.10 |
| Vigas | Flexão, cortante, saque, içamento, montagem e uso final; extremidade e dente Gerber; flecha em três fases | Vigas armadas na situação final | PRE.11, PRE.12 |
| Pilares | Pior caso entre lances e etapas, saque/transporte nas alças e levantamento pelo furo; armadura única na peça | Pilares por lance, na situação final | PRE.13 |
| Cálice | Dimensionado depois da fundação, com desenho no detalhe dela | Blocos e sapatas; sem cálice | PRE.14 |
| Desenhos | Fôrma e armação por grupo de peças iguais; quantitativo de peças, volumes e pesos | Igualar elementos, editores, emissão e tabela de ferros; tudo por elemento, não por peça | PRE.15 a PRE.18 |
| Protensão | Viga e painel protendidos, tensões no ato e no final | Vigas e lajes pós-tracionadas; sem pré-tração em pista | PRE.20 a PRE.22 |
| Outros | Painel de fachada, laje π, calculadora de alça, água pluvial no pilar | Nada | PRE.23 |

O que o PREO não faz, segundo a documentação dele, e aqui pode ser melhor: a torção do consolo na viga não vai sozinha ao
dimensionamento dela; o momento da carga adicional do consolo é digitado à mão; o cintamento do topo do pilar, o embutimento e o
reforço de insertos são manuais; a armadura negativa da capa não é dimensionada. A documentação de desenhos também não descreve planta de
montagem.

## 2. NBR 9062:2017

A norma está no escritório (`LEVANTAMENTO-FONTES.md`) e o Estructo só tem ficha do consolo e da almofada. A ficha por item é a PRE.1 e vem
antes de qualquer motor. O que já se sabe por **fonte secundária** [10], a conferir na norma:

- fator de restrição à rotação αR: articulada abaixo de 0,15, semirrígida de 0,15 a 0,85, rígida acima de 0,85;
- rigidez secante da viga na análise global: 0,5·Eci·Ic, e 0,55·Eci·Ic com ligações semirrígidas em até quatro pavimentos.

Não confirmados por fonte e fora deste texto até a ficha: majoradores das situações transitórias, limites de deslocamento
horizontal, tolerâncias, cálice, tirantes contra colapso progressivo.

**Cuidado:** o fator do TQS (0 a 1) e o αR precisam ser provados iguais antes de um alimentar o outro. O fator do Estructo é
f = K/(K + 3·E·I/L) (`analitico/articulacao.py`), e a comparação depende do vão e da inércia que a norma manda usar no αR.

## 3. Valores padrão da documentação do TQS (só referência)

γf das etapas 1,20. Pilar: fck de saque 0,30 e de levantamento 0,70 do final, carga × 1,50 nas duas, alça a 0,20 e furo a 0,17 da
altura, a partir do topo. Alça da viga a 0,20 do vão. Os que contrariarem a norma viram critério com o padrão do TQS e entram em «Rever pela norma» (D-2240).

## 4. Referências

1. TQS Docs, Edifício Pré-moldado, https://docs.tqs.com.br/Docs/Details?id=3734&language=pt-BR
2. TQS Docs, Etapas Construtivas, id 3735
3. TQS Docs, Lançamento: parte I, id 3736, e parte II, Consolos, id 3747
4. TQS Docs, Análise Estrutural, id 3738; Modelagem do consolo, id 3479
5. TQS Docs, Desenhos de Fôrmas, id 3739
6. TQS Docs, Vigas, id 3741; Pilares, id 3742; Consolos, id 3743
7. TQS Docs, Lajes, id 3744; Cálices, id 3745; Calculadoras, id 1354688292
8. TQS Docs, exemplo passo a passo, ids 3261 e 3262
9. TQS Docs, PREO AG Treinamento, id 3213
10. Ligações semirrígidas ao momento fletor no projeto, UFU, https://repositorio.ufu.br/bitstream/123456789/28142/5/
11. Memorial de uma obra do escritório calculada com o PREO (material privado, fora do repositório): critérios de um caso real
