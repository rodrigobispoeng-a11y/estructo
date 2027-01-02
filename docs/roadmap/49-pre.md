## PRE. Edifício pré-moldado (pedido do Eng. Rodrigo, 23/12/2026: «adicionar o modelo de edifício como pré-moldado é possível, aproveitando a interface hoje do Estructo?»)

Referências: módulo PREO do TQS e NBR 9062:2017. Levantamento, comparação e fontes: `docs/analise/PRE-MOLDADO-ESCOPO.md`. Dúvidas
D-2780..2789. Ordem = prioridade. Regras da frente: padrão igual ao do TQS adotado sem consulta; motor novo só com oráculo
independente; tela e prancha com ok visual. Edifício comum não muda: tudo atrás da funcionalidade «Pré-moldados».

Decisão do Eng. Rodrigo (23/12/2026): concreto armado primeiro, PRE.1 a PRE.19; a protensão (bloco F) vem na segunda entrega.

**A. Base (sem tela)**

- [x] PRE.1 Ficha da NBR 9062:2017 por item, lida do exemplar do escritório: ligações e αR, rigidez na análise global, deslocamentos,
  situações transitórias, tolerâncias e folgas, consolo, dente Gerber, cálice, cobrimento, ligação entre concretos e colapso
  progressivo. Fórmula e número do item, sem texto da norma. Pronto quando cada fatia abaixo souber que item usa.
  Feito em 24/12/2026: `docs/normas/ficha-9062-2017.md` (seção 12 = item por fatia); D-2780 a D-2784
- [ ] PRE.2 Edifício de referência no TQS (EST-PRE-01: 3 pisos, 4 etapas, consolos, uma viga com dente Gerber, laje alveolar, cálices): confirmar que a
  licença abre o PREO, processar e guardar em `privado/` as listagens de cada etapa. Precisa do notebook. Pronto com o inventário
  dos arquivos e das palavras do LDF
  _25/12/2026: a licença do escritório não tem o módulo de pré-moldados, e o edifício não pode ser processado. Os valores de fábrica foram lidos no arquivo de
  critérios e adotados (D-2974)._

**B. Lançar e analisar a estrutura pronta**

- [x] PRE.3 Dados do edifício: tipo «Pré-moldado» liga a funcionalidade; fck final, de saque e de levantamento de vigas, pilares e
  lajes; cobrimento próprio; categoria «Pré-moldados» na Central de critérios
  Feito em 24/12/2026: aba «Pré-moldados» nos Dados do edifício (só nesse tipo), 3 critérios, avisos na Central; D-2785.
  Nenhum cálculo lê estes dados ainda: a PRE.4 é a primeira
- [x] PRE.4 Peça, em três partes (a folga no apoio, o engastamento e os limites já saem na primeira):
- [x] PRE.4a Viga e pilar com o comprimento real da peça (folga no apoio, trecho no cálice), volume e peso; peças iguais numa fôrma só;
  comprimento e peso máximos na Central de avisos; relatório «Peças pré-moldadas» e prancha de fôrma própria
  Feito em 24/12/2026: pasta «Pré-moldados», etapa no Gerar detalhamento, marca «Moldada no local», 4 critérios; D-2786
- [x] PRE.4b Seções de catálogo I, T, L e calha, e o rebaixo na ponta, na peça, no peso e na prancha
  Feito em 24/12/2026: campos no painel da viga, avisos PRE-11 e PRE-12, tarja no detalhe de armadura; D-2787
- [x] PRE.4c Capa e mesa de solidarização; peça (com a seção e o dente reais) e capa em cores diferentes no 3D
  Feito em 24/12/2026: quatro campos no painel da viga, laje recortada pela peça e pela capa, IFC e viewer; D-2789
- [x] PRE.5 Consolo e dente Gerber no lançamento: usa o consolo da P.12e1c (outra frente; não refazer aqui). Viga sobre consolo na
  cota certa; a consistência oferece «criar consolo», «mover a viga» ou «criar dente Gerber»
  _Conferido no código em 24/12/2026 (auditoria): PRE.5a a PRE.5c (#2143) e consolo do P.12e1c (#2138)._
  - [x] PRE.5a Cota da viga no apoio, sem o consolo: a consistência acha a viga fora da cota no topo do pilar e a corrige (mover a viga, dente Gerber ou
    topo do pilar), e diz o nível do consolo que falta
    Feito em 24/12/2026: D-2830
  - [x] PRE.5b Com o consolo da P.12e1c1: viga sobre consolo na cota, «criar consolo» e «acertar o consolo», e o consolo no peso da peça
    Feito em 24/12/2026: D-2832
  - [x] PRE.5c Viga sobre a aba de um L ou T invertido e sobre o topo de outra viga: a peça deixa de ser cortada na face; o apoio errado no pilar vira erro
    Feito em 24/12/2026: D-2834
  - [x] PRE.5d Títulos dos consolos na planta de fôrmas fora dos títulos de vigas e pilares e sem um sobre o outro
    Feito em 26/12/2026: `estructo/titulos_consolos.py`
- [ ] PRE.6 Ligação no pórtico e na grelha: peso próprio com a viga articulada e o resto com o engaste da ligação, somados; apoio
  excêntrico no consolo por barra rígida; αR calculado ou imposto. Reusa `analitico/articulacao.py`. Antes do código, ADR das
  ligações e etapas `[validação]`. Pronto com a etapa «Acabada» do EST-PRE-01 comparada (tolerâncias da obra-padrão)
  - [x] ADR-0022, ligações e etapas, adotado pela regra 21 (D-2835)
  - [x] PRE.6a Peso próprio articulado e o resto com o fator da ligação, no pórtico, na grelha e na transferência; ligação por viga
    Feito em 24/12/2026: D-2836
  - [x] PRE.6b Reação no consolo e na aba por barra rígida, a 0,6667 do comprimento
    Feito em 24/12/2026: D-2837 a D-2839
  - [x] PRE.6c Calculadora da ligação (αR, classe, My,lim e fator f) e avisos
  - [x] PRE.6d Seção de catálogo, capa (rigidez e peso) e fck da peça na análise e no dimensionamento
    Feito em 24/12/2026: D-2920 a D-2923
  - [x] PRE.6e Articulação e engaste da ponta no apoio certo ao dividir, unir e espelhar vigas; articulação na grelha moldada no local com pilar largo (D-2836)
    Feito em 24/12/2026: D-2927
  - [x] PRE.6f Seção por trecho, desnível da ponta e carga em trecho certos ao dividir, unir e espelhar vigas
    Feito em 24/12/2026: D-2927
  - [x] PRE.6g Excentricidade digitada no vão da viga no lugar da excentricidade da viga, sem somar
    Feito em 24/12/2026: D-2927
  - [x] PRE.6h «Mover face» e «Ajustar face» pela face do trecho clicado, com largura ou excentricidade própria
    Feito em 24/12/2026: D-2927
  - [x] PRE.6i Excentricidade do trecho na ida e na volta da ponte com o TQS (conferida na rodada EST-EXC, 24/12/2026, D-2927)
  - [x] PRE.6j Critério «viga solidarizada apoia no consolo», desligado como no TQS: nas cargas depois da solidarização, o vão vai até o pilar (D-2835 e D-2974). Feito em 25/12/2026: D-2975
  - [ ] PRE.6k Mola da ligação da calculadora com a rigidez da viga no ELU: a mola aplicada tem de ser o Rsec (D-3613)
- [x] PRE.7 Estabilidade: rigidez de vigas e pilares da NBR 9062, γz e P-Δ com as ligações, deslocamento no topo; aviso quando a
  estabilidade depende só dos pilares engastados na base
  Feito em 26/12/2026: D-3610 a D-3612; tipo da edificação deduzido das lajes, limites da tabela 7 e critério para o γz inteiro
- [x] PRE.8a Laje alveolar: distribuir painéis no contorno (largura, apoio, recorte, faixa de ajuste), capa, carga só para os apoios,
  planta, 3D, IFC, relatório e desenho de cada posição. Sai «NÃO VERIFICADO» (D-3080 a D-3082)
- [x] PRE.8b Laje alveolar: verificação pela tabela do fabricante (vão × sobrecarga), importada pelo usuário (D-3083)
- [x] PRE.8c Laje alveolar pela NBR 14861:2022: repartição transversal, apoio mínimo e combinação (D-3085, D-3086)
- [x] PRE.8d Laje alveolar: painel até o eixo da viga ou passando direto, e ajustes à mão nos encontros (D-3084)
- [x] PRE.8e Laje treliçada no edifício pré-moldado: fck e cobrimento da peça no cálculo, vigotas no relatório de peças, lado sem viga, e
  saque, içamento, montagem e escoramento com planta própria (D-3310 a D-3312)

**C. Etapas construtivas**

- [x] PRE.9 Regiões e etapas: tabela «monta até o piso / solidariza até o piso» por região, região nos elementos, cargas por etapa
  (peso próprio, parte das permanentes, vento, desaprumo), 3D colorido por etapa com controle para avançar a montagem
  - [x] PRE.9a Regiões e etapas no modelo e o edifício de cada etapa deduzido, com avisos e sugestão. Feito em 25/12/2026: D-3614
  - [x] PRE.9b Tabela das etapas na tela, região nos elementos escolhidos e 3D colorido pela etapa. Feito em 25/12/2026; ok visual no PR
- [ ] PRE.10 Processar as etapas: um modelo por etapa, γf próprio, estabilidade de cada uma e envoltória única para o
  dimensionamento. Pronto com as etapas do EST-PRE-01 comparadas e o tempo e a memória medidos
  - [x] PRE.10a Cálculo de cada etapa e envoltória em vigas, pilares, sapatas e blocos; tempo e memória medidos. Feito em 26/12/2026: D-3615
  - [x] PRE.10b1 Radier, brocas, tubulões, punção, planta de cargas e flecha das vigas pela envoltória das etapas. Feito em 26/12/2026: D-3616
  - [x] PRE.10b2 γz e esforços de cada etapa na janela de estabilidade e no visualizador de esforços. Feito em 26/12/2026; ok visual no PR
  - [x] PRE.10b3 Menos tempo e memória no processamento por etapas
  - [x] PRE.10d Combinações das etapas na lista «Resultado» da interação solo-estrutura e lista «Modelo» do visualizador em dia com as etapas. Feito em 26/12/2026; ok visual de Rodrigo no cartão (#2679)
  - [x] PRE.10e Aviso de resultado desatualizado no visualizador de esforços, em todos os modelos da lista. Feito em 26/12/2026; ok visual de Rodrigo no cartão (#2688)
  - [ ] PRE.10f Etapas, o que ficou: flecha das lajes e perfis de aço por etapa, vento e laje na montagem do pilar, e medida numa obra grande
  - [ ] PRE.10c Comparar com as etapas do EST-PRE-01 (espera a licença do módulo de pré-moldados)

**D. Dimensionar a peça (concreto armado)**

- [x] PRE.11 Viga: saque, içamento, montagem e uso final; cortante na interface com a capa; armadura negativa da capa; flecha em três
  fases; posição das alças
  - [x] PRE.11a Saque, içamento e montagem com a peça sozinha, uso final com a capa e a ligação entre as duas (cortante na junta)
    Feito em 24/12/2026: D-2925 e D-2926; a peça com capa e ponta articulada sai por peça, sem a tarja
  - [x] PRE.11b Armadura negativa da capa, na viga com engaste na ligação
    Feito em 24/12/2026: D-2928; desenho próprio da obra, e a viga com engaste sai por peça, sem a tarja
  - [x] PRE.11c Flecha em três fases (peça sozinha, composta e final)
    Feito em 24/12/2026: D-2929; a final por fases toma o lugar da flecha da grelha na Central, nos relatórios e na memória
  - [x] PRE.11d Posição das alças: a que iguala os momentos ou a digitada, e a conferência do tombamento lateral
    Feito em 24/12/2026: D-2970; 20 % continua o padrão, e o tombamento é conferido pelo método de Mast, com aviso
  - [x] PRE.11e Junta com a capa: conferir as condições do 6.3.5 antes de dispensar armadura (contra a segurança)
    Feito em 25/12/2026: D-3347; junta estreita ou com engaste leva 0,2 %, e a larga leva o cortante todo no estribo
  - [x] PRE.11f Negativo sem barra mais curta que a ancoragem, na capa com vãos curtos e carga alta
    Feito em 26/12/2026: D-3708
- [x] PRE.12 Extremidade e dente Gerber: biela, tirante, suspensão, costura e estribos, também como calculadora isolada
  Feito em 26/12/2026: o cálculo saiu com a PRE.16c e a PRE.16e; a calculadora «Dente Gerber», com prancha e ferros em 3D, na D-3622
- [x] PRE.13 Pilar: peça inteira com armadura única, saque e transporte nas alças, levantamento pelo furo, pior caso entre lances e
  etapas, momento do consolo e estribos junto de consolo e embutimento
  Feito em 24/12/2026: D-2971. As etapas por quadro, com vento e laje na montagem, vêm com a PRE.10
- [x] PRE.13b Pilar: bainha da armadura da capa na fôrma, cintamento do topo e armadura da face × tirante do consolo
  Feito em 25/12/2026: D-2977 a D-2979; bainha corrugada grauteada
- [x] PRE.13c Pino dos consolos (o desenho saiu com a PRE.13, D-2972): cálculo, barra na armadura do consolo e furo na viga
- [x] PRE.13d Pilar: armadura única e bainhas da capa em «Ferros em 3D», no IFC, no Viewer e no Tekla
  Feito em 26/12/2026: D-3621
- [x] PRE.13e Viga: armadura por peça em «Ferros em 3D», no IFC, no Viewer e no Tekla
  Feito em 26/12/2026: D-3624; falta a armadura da capa e a do painel π
- [x] PRE.13f Consolo: armadura junto da do pilar em «Ferros em 3D», no IFC, no Viewer e no Tekla
  Feito em 26/12/2026: D-3625; falta o tirante passante nos consolos opostos, que muda a prancha
  Feito em 26/12/2026: D-3621; falta o mesmo para a viga pré-moldada
- [x] PRE.13g Pilar: tensão na almofada da viga que assenta no topo
  Feito em 26/12/2026: D-3626
- [x] PRE.13h Consolos em faces vizinhas: altura útil do tirante que passa por baixo, igual no cálculo, na prancha e no 3D
  Feito em 26/12/2026: D-3627
- [x] PRE.13i Consolo: cobrimento contado até o estribo, no cálculo, na prancha e no 3D
  Feito em 26/12/2026: D-3700 e D-3701
- [x] PRE.13j Consolos opostos: tirante e costura passantes, na prancha e no 3D
  Feito em 26/12/2026: D-3702
- [x] PRE.13k Viga I e T: estribo da mesa com o cobrimento medido na mísula
  Feito em 26/12/2026: D-3703
- [x] PRE.13l Consolos opostos de medidas diferentes: cada um com o seu tirante, lado a lado no 3D, com aviso quando não cabem
  (D-3704)
- [x] PRE.13m Armadura do painel π em «Ferros em 3D», no IFC e no Viewer: nervuras, tela da mesa e tela da capa (D-3705)
- [x] PRE.13n Armadura da capa da viga pré-moldada em «Ferros em 3D», no IFC e no Viewer (D-3706)
- [x] PRE.13o «Ferros em 3D» a partir do detalhe do consolo do edifício (D-3707)
- [x] PRE.13p Ganchos dos estribos da viga pré-moldada desviando das barras da capa, no 3D e no IFC (D-3882)
- [x] PRE.13q Aviso no IFC e no Viewer quando o consolo é de pilar moldado no local, sem as barras no modelo (D-3707)
- [x] PRE.13r Ganchos dos estribos das pontas da viga pré-moldada passando entre as barras da capa com a rigidez da D-3610 (D-3882)
- [x] PRE.13s Barra de canto da capa assentada na dobra do estribo pela bitola dela, com bitolas diferentes no apoio (D-3706)
- [x] PRE.14 Cálice em bloco e sapata: paredes lisas, rugosas ou com chaves, embutimento, paredes e punção na montagem, também como
  calculadora
- [x] PRE.14b Cálice no modelo 3D e no IFC, concreto e fôrma dele nos quantitativos e contorno na planta de fundações
  Feito em 26/12/2026: D-3620; o enchimento em volta do pilar é peça à parte

**E. Produzir e montar**

- [x] PRE.15 Agrupar peças iguais em fôrma e em armação (VP1, PP1, LP1), com a contagem; reusa «Igualar elementos»
  - [x] PRE.15a Vigas de mesma fôrma com uma armadura só, pela envoltória, com limite de aço a mais em critério
    Feito em 01/01/2027: D-4540; com o critério em 0, o padrão, nada muda
  - [x] PRE.15b O mesmo para os pilares, na prancha e no memorial
    Feito em 01/01/2027: D-4540
  - [x] PRE.15c Nome do grupo e letra de cada peça («FV1-a») na lista de peças, com o desenho de armação ao lado
    Feito em 01/01/2027: D-4541
  - [x] PRE.15d Viga girada 180° como a mesma peça
    Feito em 02/01/2027: D-4543
- [x] PRE.16 Pranchas de fabricação no formato do TQS (pedido do Eng. Rodrigo, 24/12/2026: «detalhamento de fôrmas e armaduras dos
  elementos pré-moldados idêntico ao TQS»; passa à frente da fila), em partes:
  _Conferido no código em 29/12/2026: PRE.16a a PRE.16g na main._
- [x] PRE.16a Fôrma: viga em planta, elevação e seção; pilar em pé, em duas vistas, com níveis e cortes; quadro de volume e peso
  Feito em 24/12/2026: D-2788
- [x] PRE.16b Armadura do pilar por peça inteira, ao lado da fôrma, com a tabela de ferros (com a parte da PRE.13 de que depende: armadura
  única, saque e levantamento)
  Feito em 24/12/2026: D-2820
- [x] PRE.16c Armadura da viga por peça, com as pontas e o dente (com as partes da PRE.11 e da PRE.12 de que depende)
  Feito em 24/12/2026: D-2821
- [x] PRE.16d Consolo na fôrma do pilar: vistas com o que fica atrás tracejado, cotas, nível do topo e um corte por nível de consolos
  Feito em 24/12/2026: D-2822
- [x] PRE.16e Dente e apoio da viga pela regra do TQS, com a da NBR 9062 em critério e aviso quando ela pede mais tirante
  Feito em 24/12/2026: D-2823
- [x] PRE.16f Vista 3D da peça com alças e centro de gravidade, e estribos e laços um a um na elevação armada da viga
  Feito em 24/12/2026: D-2824
- [x] PRE.16g Barras e laços por dentro do estribo mais grosso da ponta, e costura abaixo das barras de cima
  Feito em 26/12/2026: D-3623
- [x] PRE.17 Planta de montagem por etapa e lista de peças (quantidade, volume, peso, pavimento e etapa), em prancha e em planilha
  _Em parte (29/12/2026): plantas de montagem das vigotas (PRE.8e) e dos painéis π (PRE.23a3), por pavimento._
  Feito em 01/01/2027: vigas e pilares por pavimento e etapa, relatório e planilha (D-4542)
- [x] PRE.17b Plantas de montagem dos painéis π e das vigotas separadas por etapa (D-4544)
- [x] PRE.17c Planta de montagem dos painéis alveolares por pavimento e etapa (D-4545)
- [ ] PRE.18 Peça, grupo e etapa no IFC e no Viewer 3D
- [ ] PRE.19 `[validação]` Aceite da primeira entrega: EST-PRE-01 do lançamento à emissão, com o placar × TQS e as pranchas

**F. Segunda entrega: protensão e complementos**

- [ ] PRE.20 Pré-tração em pista: transferência por aderência, isolamento de cordoalhas, perdas e tensões no ato e no final; motor e
  calculadora, com oráculo de livro
- [ ] PRE.21 Viga pré-moldada protendida no edifício, com as situações da PRE.11
- [ ] PRE.22 Laje alveolar por cálculo próprio: flexão, cortante sem estribo, fendilhamento, tensões e flecha
- [ ] PRE.23 Complementos, um de cada vez, a pedido: painel de fachada, laje π, escada pré-moldada, alça e inserto com cálculo, água
  pluvial no pilar, tirantes contra colapso progressivo (a NBR 9062 não os exige)
- [x] PRE.23a Laje π (duplo T) em concreto armado, sem protensão
  - [x] PRE.23a1 Cálculo do painel: saque, içamento, montagem sem escora, uso final com a capa, mesa, pontas e flecha (D-3340 a D-3343)
  - [x] PRE.23a2 Lançamento no contorno, corte nas bordas, grelha, 3D, relatório de peças e memória (D-3344 e D-3345)
  - [x] PRE.23a3 Desenho da peça (fôrma, armadura e tabela de ferros) e planta de montagem (D-3346)
- [x] PRE.23b Laje π: alça de içamento em barra lisa A36, na memória e na prancha (D-3880)
- [x] PRE.23c Laje π: junta entre painéis conferida na capa e conector soldado das mesas, na prancha e na montagem (D-3881)
- [x] PRE.23d Laje π: alça e conector em «Ferros em 3D», no IFC e no Viewer (D-3883)
- [x] PRE.23e Laje π: alça ao espaçamento mínimo das barras de baixo e conectores fora de recorte e furo com a carga conferida, na prancha, na montagem e no 3D (D-3883)
- [x] PRE.23f Laje π: cantoneira do conector no IFC e no Viewer; em «Ferros em 3D», a tela da mesa só encosta nos estribos da nervura 20/24 com mesa de 5 cm e da 16/20 com mesa de 4 cm, que voltam a ter gancho (D-3883)
- [x] PRE.23k Laje π: em «Ferros em 3D», a tela da mesa na nervura 20/24 sai de dentro dos estribos: assenta neles com mesa de 4 cm e tem os fios de través entre eles e as barras com mesa de 6 cm e altura de 40 (D-3883)
- [x] PRE.23p Laje π: em «Ferros em 3D», alça de içamento na nervura 12/18 com três barras de cima: passa entre a do meio e a do canto; vale também para a alça fina na alma de 12 cm da viga I (D-3883)
- [x] PRE.23g Viga e pilar: alça de içamento em barra lisa A36, na memória, na prancha, em «Ferros em 3D», no IFC e no Viewer (D-4100)
- [x] PRE.23h «Ferros em 3D» da viga I de alma de 12 cm sem trecho maciço na ponta abre: o laço desvia da diagonal do estribo da mesa na alma (D-3624)
- [x] PRE.23q Vigas I, L e T invertidos: em «Ferros em 3D», a alça de içamento grossa passa ao lado da barra do meio e dos estribos na alma de 12 cm (D-4100), e os estribos da aba baixa e do dente largo ficam com o cobrimento (D-3624)
- [x] PRE.23r Viga I pré-moldada em «Ferros em 3D»: sem choque entre os estribos das duas mesas, a segunda camada, a barra emendada, os laços e a alça, com capa e acima de 12 m (D-3624 e D-4100)
- [x] PRE.23s Vigas L e T invertidos: segunda camada só na alma, por cima do estribo da aba, e ganchos que cabem no concreto, no cálculo, na prancha e em «Ferros em 3D» (D-3624)
- [x] PRE.23i Vento no diafragma da laje alveolar e da π: junta, bordas e ligação com o pilar, no relatório de peças e nos avisos do global (D-4101)
- [x] PRE.23j Diafragma nas pranchas: barras de borda, tela a mais nas juntas e ligação com o pilar por bainhas (D-4102 a D-4104)
- [x] PRE.23l Diafragma: laje sem capa, pelos conectores ou pelo graute das juntas, e laje em pedaços separados (D-4105 e D-4106)
- [x] PRE.23m Diafragma: desaprumo somado ao vento, quando o pórtico o tem (D-4107)
- [x] PRE.23n Laje alveolar e π sem capa no lançamento e na tabela do fabricante, com a cinta de contorno e as barras da ponta dos painéis na prancha (D-4109, D-4210)
- [x] PRE.23o Diafragma: ligação do piso no topo do pilar que termina nele (cobertura), com barras do pilar dobradas na capa, na fôrma e na armação do pilar (D-4108)
- [ ] PRE.24 Ponte com o TQS: importar e gravar edifício do PREO (peças, consolos, regiões e etapas)
- [x] PRE.23t Diafragma: ligação da viga que passa pelo vazio entre pedaços de laje, com barras na capa e bainhas nos pilares, na prancha e na fôrma (D-4211)
- [x] PRE.23u Laje π sem capa: barras que saem da mesa nas pontas do painel e ancoram na cinta, na prancha do painel e na planta do diafragma (D-4212)
- [x] PRE.23v Diafragma sem capa: canto reentrante da cinta, com as barras na viga de dentro e bainhas nas duas direções do pilar do canto (D-4213)
- [x] PRE.23w Diafragma do piso que mistura lajes com e sem capa: o aço na cinta em todo o piso, com a capa levando a força até ela (D-4214)
- [ ] PRE.23x Viga L invertido de 60 × 80 com 9 m e 30 kN/m: primeiro estribo da aba × ganchos da ponta (`tools/bench/varrer_colisoes_vigas_pre.py
  --abas`)
- [ ] PRE.23y Diafragma: canto reentrante com capa curto demais depois do canto, que hoje só avisa (D-4102), e a planta do piso misto com três
  alturas de laje, que vai a 1:100 e encosta textos
