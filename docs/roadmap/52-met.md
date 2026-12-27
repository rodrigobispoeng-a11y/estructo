## MET. Perfis metálicos laminados, soldados e formados a frio (pedido do Eng. Rodrigo, 25/12/2026: «Implemente o dimensionamento de perfis metálicos, ligações com análises por MEF igual ao idea statica ou cype connect»)

Levantamento, normas, comparação com outros programas e fontes: `docs/analise/PERFIS-METALICOS-ESCOPO.md`. Dúvidas D-3040..3049.
A ordem abaixo é a de trabalho; os blocos C e D podem andar em paralelo com o B. Regras da frente: cálculo só com oráculo
independente; padrão do TQS adotado sem consulta onde o MetalCheck cobre; tela e prancha com ok visual; edifício de concreto não muda.

- [x] MET.0 Começar agora: ordem do Eng. Rodrigo de 25/12/2026, que substitui a de 09/11/2026

**A. Base (sem tela)**

- [x] MET.1 Ficha da NBR 8800:2024 por item (`docs/normas/ficha-8800-2024.md`), com o que mudou da de 2008; falta conferir com a correção de 2025
  (D-3040). A ficha da NBR 14762:2010 vai com a MET.7
- [x] MET.2 Propriedades da seção (`estructo/aco/secoes.py`): áreas, inércias, módulos elástico e plástico, torção, empenamento e centro de
  cisalhamento, para I, U, Ue, L, T e tubos, e de qualquer linha média aberta (`parede_fina.py`), que atende Z e cartola; catálogos de
  soldados CS, CVS e VS e de tubos (D-3043). 85 perfis W e HP conferidos com o catálogo do TQS

**B. Laminados e soldados, barra isolada (NBR 8800)**

- [x] MET.3 Tração, compressão com flambagem por flexão, torção e flexo-torção, e largura efetiva (5.2, 5.3)
- [x] MET.4 Flexão com flambagem lateral, da mesa e da alma, cortante e esforços combinados (5.4, 5.5, Anexos D e E); a flecha (Anexo B) entra com
  a barra carregada da MET.5
- [x] MET.4b I de mesas diferentes, T e dupla cantoneira fletidos (D.2.3, D.2.4, D.2.8), barra composta de duas cantoneiras (5.3.6) e torção em
  tubos (5.5.2), em `aco/monossimetricas.py` (D-3046)
- [x] MET.4c Dupla cantoneira na calculadora «Perfil metálico»: afastamento, ligações intermediárias e momento dos dois sinais
- [x] MET.5 Calculadora «Perfil metálico» (`aco/barra_carregada.py`): barra com vão, apoios, travamentos e cargas; combinações, diagramas e
  flecha; aproveitamento por verificação com a conta aberta; «Achar o mais leve»; seção, esquema 3D e memória em PDF (D-3045)
- [x] MET.6 Comparação com o MetalCheck nas edições 2008 e 2024: 458 de 549 valores a até 2 %; o resto explicado na D-3047 (`docs/validacao/METALCHECK-MET6.md`)

**C. Formados a frio (NBR 14762)**

- [x] MET.7 Força e momento críticos local, distorcional e global por faixas finitas, conferidos com os casos publicados do CUFSM
- [x] MET.8 Compressão, flexão, cortante, combinados e força concentrada, pelo método da seção efetiva e pelo da resistência direta (D-3042)
- [x] MET.9 Dobrados na mesma calculadora; terça sob telha com sucção (Anexo F) e linhas de corrente (D-3063)
- [x] MET.9b Terça contínua com transpasse na calculadora «Perfil metálico» (`aco/terca_continua.py`, D-3064). Pronto com ok visual
- [x] MET.9c Corrente inclinada e escora da cumeeira na mesma calculadora (D-3065). Pronto com ok visual
- [x] MET.9d Cantoneira dobrada (D-3066) e caixão de dois U ou Ue (D-3067) na mesma calculadora. Pronto com ok visual
- [x] MET.9f Parafusos do transpasse e do suporte da terça contínua (`aco/parafusos_transpasse.py`, D-3068) e terça com força axial, com a
  compressão da corrente inclinada na terça da cumeeira (D-3069). Pronto com ok visual
- [x] MET.9g Terça contínua com transpasse no edifício metálico (`aco/terca_do_edificio.py`, D-3320): opção na macro de terças, dois perfis no
  transpasse no pórtico, linha inteira verificada com os esforços do edifício, parafusos pelos critérios e relatório. Pronto com ok visual
- [x] MET.9h Telha como travamento das terças no edifício metálico, com o Anexo F na sucção, por critério (D-3321). Pronto com ok visual
- [x] MET.9i Terça com transpasse no 3D e no IFC com um perfil por vão, sobrepostos nos apoios; cortar, esticar, inverter ou mover a barra leva os
  transpasses (`barras_metalicas.perfis_da_linha`, `transpasses_na_nova_posicao`). Pronto com ok visual
- [ ] MET.9e Série Z no catálogo (espera a NBR 6355, D-3041)

**D. Ligações por elementos finitos (como o IDEA StatiCa e o CYPE Connect; escopo, seção 3.1)**

- [x] MET.10 Resistência de parafuso, solda, furo e rasgamento pela NBR 8800 (6.2, 6.3 e 6.5), que verifica o que a análise entrega (D-3051)
- [x] MET.10b Chumbador e base de pilar (6.7), com a placa de base da MET.14b (D-3056)
- [x] MET.10d Chumbador em J, parabolt e químico (haste ASTM A193 B7) na placa de base, pela EN 1992-4 (D-3058)
- [x] MET.10e Rigidez do chumbador e do concreto da base como no CYPE Connect (D-3058)
- [ ] MET.10c Parafuso autoatarraxante (14762, 10.5)
- [x] MET.11 Casca elastoplástica em camadas no `estructo/mef/`, com escoamento de von Mises e patamar quase plano. Pronto com placa e viga até o
  colapso plástico, contra a solução exata
- [x] MET.12 Parafuso (tração, corte e contato no furo), solda e contato entre chapas. Pronto com emenda, T e efeito de
  alavanca contra a conta da norma (D-3052; provado também com a chapa de topo do CYPE Connect)
- [x] MET.12b Solda da mesa comprimida como no CYPE Connect e o segundo caso dele, com a viga girada (D-3053)
- [x] MET.12c Rasgamento em bloco nas chapas e ligação por atrito, com a protensão da Tabela 19 (D-3054)
- [x] MET.13 Calculadora «Ligação metálica» (Ferramentas, grupo Aço e unidades): cinco modelos, árvore de barras, esforços e operações, medidas
  sugeridas, malha automática, vista 3D com verificação geral, deformação plástica, tensão, deslocamento e forças nos parafusos, tabelas por
  chapa, parafuso e solda com a conta e memorial em PDF
- [x] MET.13b Detalhe da ligação em DXF: elevação, corte, chapas soltas com os furos cotados, soldas, lista de materiais (D-3232)
- [x] MET.13c Animação da ligação de zero à carga que ela leva, e do modo de flambagem, com gravação em GIF
- [ ] MET.13d Cortes e enrijecedores livres na calculadora
- [x] MET.14a Cantoneiras de abas iguais na alma da viga, parafusadas na viga e na mesa do pilar (D-3055)
- [x] MET.14b Placa de base com chumbadores sobre bloco de concreto: pressão no concreto e cortante por atrito, arruelas soldadas ou placa de
  cisalhamento (D-3056)
- [x] MET.14c Nó de treliça: chapa soldada no pilar ou banzo I e barras de duas cantoneiras parafusadas, com uma força por barra (D-3057)
- [x] MET.14d Treliça com banzo de cantoneiras ou de perfil U parafusado na chapa de nó (D-3233)
- [x] MET.14e Força mínima de 45 kN (6.1.5.2) avisada em todos os tipos de ligação, não só no nó de treliça
- [x] MET.14f Viga na alma do pilar, viga em viga com recorte e barra de treliça de uma cantoneira só ou de perfil U (pedido da frente que cria a
  ligação a partir do nó do modelo) (D-3234, D-3235)
- [x] MET.15 Rigidez da ligação (momento × rotação, classe e valor para o pórtico) e flambagem das chapas (D-3230, D-3231)

**E. Cobertura metálica sobre o edifício**

- [ ] MET.16 Vento em cobertura pela NBR 6123:2023: pressão externa, interna e sucção local
- [ ] MET.17 Treliça de cobertura (N.7) com cargas das terças, esforços e verificação das barras; troca do perfil direto no resultado
- [ ] MET.18 Terças e contraventamentos no modelo; reações da cobertura nos pilares do pórtico de concreto

**F. Edifício metálico (referência de uso: CYPE 3D)**

- [ ] MET.19 ADR do edifício com concreto e aço: deslocabilidade, força nocional, rigidez reduzida e γz `[validação]`
- [x] MET.20a Tipo de estrutura «Metálica» nos Dados do edifício: só as ferramentas de estrutura metálica habilitadas (pedido do Eng. Rodrigo,
  25/12/2026; o que fica ligado está no escopo, seção 3.2). Pronto com ok visual
- [x] MET.20b1 Viga e pilar com perfil do catálogo no modelador, no 3D e no IFC (D-3071)
- [x] MET.20b2 Aço no pórtico, na grelha e no peso próprio; a verificação do perfil é da MET.21 (D-3072)
- [x] MET.20c1 Vistas de trabalho em qualquer plano (pavimento, eixo, alinhamento, dois e três pontos, paralela) e barras de aço em
      qualquer posição lançadas nelas, no 3D e no IFC (pedido do Eng. Rodrigo, 25/12/2026; referências: CYPE 3D e SCIA Engineer; D-3073)
- [x] MET.20c2 As barras em qualquer posição no pórtico, no peso próprio, com carga por metro e nos esforços (D-3074)
- [x] MET.20d Macros de tesoura, terças, contraventamentos (cobertura e vertical) e pilar treliçado na vista de trabalho, com prévia e parâmetros
      que se mudam depois (pedido do Eng. Rodrigo, 25/12/2026; referência: Advance Steel; D-3140 a D-3142). Pronto com ok visual
- [x] MET.20e Mais macros: linhas de corrente das terças, longarinas e montantes de fechamento com vento, mão-francesa do banzo inferior
      (D-3147 a D-3149). Ok visual do Eng. Rodrigo em 25/12/2026
- [x] MET.20f1 Pilar treliçado: flambagem do conjunto e vento direto (D-3144, D-3145)
- [x] MET.20f2 Pilar treliçado: reação na fundação, com sapata, bloco e tubulão sob os banzos (D-3146)
- [x] MET.20g Edifício por nós e barras em 3D: lançamento no espaço, vínculos externos e cargas nos nós, cópia em série e barra «Pilar» com vento
      (pedido do Eng. Rodrigo, 25/12/2026; referência: CYPE 3D; D-3180 a D-3182). Ok visual do Eng. Rodrigo em 25/12/2026
- [x] MET.20h Portas, portões e janelas no fechamento, com o vento da folha e a pressão interna da abertura dominante (D-3362)
- [x] MET.21a Verificação dos perfis no processamento global com os esforços do pórtico, avisos na Central e relatório (D-3075)
- [x] MET.21b Aproveitamento dos perfis em cores na planta e no 3D, e troca pelo perfil mais leve que atende (D-3076)
- [x] MET.21c1 Diagonais em X que só trabalham à tração (D-3077)
- [x] MET.21c2 Vento na cobertura e nas terças, com pressão interna (NBR 6123:2023)
- [x] MET.21d Importar e enviar ao TQS
- [x] MET.21e Sucção local do vento nas terças de borda (D-3110) e pressão da parede ao longo dos pilares (D-3111)
- [x] MET.21f Perfis só em verde (passa) e vermelho (não passa) na planta, no 3D, nos Relatórios e em Propriedades (pedido do Eng. Rodrigo,
      25/12/2026)
- [x] MET.21g «Aproveitamento» em Propriedades abre os perfis da mesma família com o percentual de cada um; clicar num deles pergunta e troca
      no modelo, como no CYPE 3D (pedido do Eng. Rodrigo, 25/12/2026)
- [x] MET.21h Agrupar perfis: as peças do grupo dividem perfil, extremos e giro; mudar uma muda todas (pedido do Eng. Rodrigo, 25/12/2026)
- [x] MET.21i Força e rigidez mínimas do travamento nas diagonais, terças, correntes e mãos-francesas (NBR 8800:2024, 4.12; D-3360)
- [x] MET.21j Perfil U como aço na ida e na volta do TQS (D-3361)

- [x] AS.9a Fechamentos: telha de aço e termoacústica na cobertura, telha, painel Wall, placa cimentícia, Glasroc X e painel isotérmico na parede,
      steel deck e painéis numa área, com chapas cortadas, peso, avisos, 3D, IFC e lista (pedido do Eng. Rodrigo, 26/12/2026; D-3580 a D-3583).
      Pronto com ok visual
- [ ] AS.9b Prancha de telhamento e paginação das paredes, e a lista de chapas na emissão
- [x] AS.9c Arremates: cumeeira, rufos, cantos e contorno das aberturas no 3D, no IFC e na lista, com peso (D-3584). Pronto com ok visual
- [ ] AS.9d Aberturas na cobertura e no piso, telhas translúcidas, fixadores
- [x] AS.9f Laje de steel deck: carga nas vigas e barras de apoio, fôrma na concretagem, laje mista em serviço (NBR 8800:2024, Anexo N) e catálogo do
  fabricante na tela ou por CSV (D-3675 a D-3678). Pronto com ok visual
- [x] AS.9g Viga mista com pinos (NBR 8800:2024, Anexo L): concretagem sem escora, interação parcial, flecha, pinos no 3D, no IFC, na lista e na
  prancha (D-3679 a D-3682). Pronto com ok visual
- [x] AS.9h Viga mista ao longo das nervuras do steel deck: pinos na onda baixa, carga das vigas que chegam na concretagem, planta dos pinos e cortes C e D
  (D-3800 a D-3803). Pronto com ok visual
- [x] AS.9l1 Viga mista: contraflecha (também nas outras vigas de aço), sugerida pelo programa, e viga escorada até a cura (D-4120 e D-4121)
- [x] AS.9l2 Vibração do piso de steel deck com o caminhar de pessoas (NBR 8800:2024, Anexo I, D-4124)
- [x] AS.9l3 Viga mista contínua ou de ponta rígida: a laje no momento positivo e o perfil sozinho no apoio (NBR 8800:2024, L.1.1.2 d; D-4126 a D-4128)
- [ ] AS.9l5 Viga mista contínua: barras da laje sobre os apoios na prancha e, nos perfis de mesa larga, na resistência (NBR 8800:2024, L.2.4 e L.2.5) (D-4229). Pronto, espera o ok visual da prancha
- [x] AS.9i Carga concentrada e punção na laje de steel deck, com a armadura de distribuição (D-4122)
- [x] AS.9i2 Carga concentrada do steel deck nas vigas de apoio, no pórtico e no balanço da laje (D-4123)
- [x] AS.9i3 Carga concentrada do steel deck nas sapatas, blocos, brocas e terças contínuas (D-4129)
- [x] AS.9i4 Carga concentrada do steel deck nos pilares e nas vigas de concreto armado (D-4220, D-4221)
- [x] AS.9i5 Carga concentrada do steel deck no radier, nos tubulões e na interação solo-estrutura (D-4222, D-4223)
- [x] AS.9i6 Carga concentrada do steel deck nas vigas protendidas e nos consolos (D-4224, D-4225)
- [x] AS.9i7 Carga concentrada do steel deck na flecha e na fissuração das vigas de concreto e na planta de cargas (D-4226, D-4227)
- [x] AS.9i8 Piso repetido com steel deck diferente em cada ocorrência: flecha e fissuração das vigas de concreto pela ocorrência que mais pede (D-4228)
- [ ] AS.9i9 Barras metálicas soltas apoiadas em viga de concreto: o peso e as cargas delas entram no ELU da viga (pelo pórtico), mas não na flecha nem na fissuração (pela grelha)
- [ ] AS.9l4 Cantoneira usada como viga sob laje de steel deck: a verificação olha só a carga lançada na barra e sai com aproveitamento zero
- [x] AS.9j Prancha da laje de steel deck: paginação das chapas, apoios, pinos, tela e barras sobre os apoios, cortes em 1:5, planta dos pinos, detalhes típicos e quadros (D-3683).
  Pronto com ok visual
- [x] AS.9k Armadura negativa do balanço da laje de steel deck e barras sobre a viga paralela às nervuras, na verificação e na prancha (D-3684).
  Pronto com ok visual
- [x] AS.9e Longarina por fora do pilar, com montante, correntes, aberturas e telha no lugar (D-3585; usa a MET.32). Pronto com ok visual

**G. Pranchas**

- [x] MET.22 Detalhe de fabricação na emissão: locação, plantas de montagem, elevações, bases, ligações, conjuntos com marca, chapas e lista de material
  em kg, só no edifício metálico (D-3160 a D-3163). Pronto com ok visual
- [x] MET.22d Edifício metálico do IFC de fabricação e pranchas no padrão do projeto de referência (D-3164 e D-3165). Pronto com ok visual
- [x] MET.25 Chapas, parafusos e soldas no modelo: peça simples × composta e peça individual × conjunto de fábrica, com marca, peso e desenho próprios
  (pedido do Eng. Rodrigo, 25/12/2026; D-3200 a D-3202). Pronto com ok visual
- [x] MET.26 Selecionar conjunto: a peça escolhida leva as soldadas a ela, em vermelho, para ocultar ou isolar em todas as vistas
  (pedido do Eng. Rodrigo, 25/12/2026). Pronto com ok visual
- [x] MET.27 Vista de trabalho: ocultar os rótulos dos perfis e mostrar as propriedades da peça clicada no painel à direita. Pronto com
  ok visual
- [x] MET.30 Editor de desenho das peças metálicas pelo botão direito (planta, 3D e vista de trabalho): conjunto ou peça simples, com cotas em mm da
  peça, símbolo de solda, marcas, notas, vista de detalhe e edição de linhas (pedido do Eng. Rodrigo, 25/12/2026). Pronto com ok visual
- [ ] MET.30b Editor das peças metálicas: criar vista e corte novos a partir do modelo; refazer a peça mantendo o que foi editado
- [x] MET.31 Exportar para CNC: NC no padrão DSTV de perfis e chapas e DXF das chapas, como o Tekla e o Advance Steel (pedido do Eng. Rodrigo,
  25/12/2026; D-3270 e D-3271). Pronto, ok visual do Eng. Rodrigo em 25/12/2026
- [ ] MET.31b CNC: linhas de dobra (KA) da chapa dobrada e lista MIS (`.xsr`)
- [x] MET.28 Macros de ligação na vista de trabalho: placa de base, chapa de topo, chapa simples na alma, emendas, chapa de nó e enrijecedores,
  com os perfis cortados e refeitas sozinhas (pedido do Eng. Rodrigo, 25/12/2026; D-3203 e D-3204). Pronto com ok visual
- [x] MET.29 Ligações do projeto: criar a de qualquer nó, com os perfis e os esforços do pórtico já na calculadora; grupos sugeridos de nós de mesmos perfis e
  esforços parecidos, com um detalhe só; «Importar ligações» para o 3D (pedido do Eng. Rodrigo, 25/12/2026; D-3260 a D-3263)
- [ ] MET.29b Vigas dos dois lados do pilar na mesma conta (D-3262); viga na alma do pilar e viga em viga na calculadora ligada ao projeto
- [ ] MET.29c Ajustar sozinho o detalhe sugerido que não atende: engrossar chapa, solda e parafuso até passar
- [ ] MET.28b Folhas de locação de bases e de ligações pelas macros; cantoneiras na alma; peso da treliça com os cortes (D-3204)
- [ ] MET.25b Símbolo de solda (AWS A2.4) nas vistas dos conjuntos, `IfcElementAssembly` por conjunto no IFC e resistência das soldas lançadas (D-3200)
- [x] MET.28 Nome dos nós: os de mesma ligação com o mesmo nome (DET. 01, DET. 02…) nas plantas, elevações e cortes, e a quantidade no detalhe e no quadro de nós (D-3240 e D-3241)
- [x] MET.28b Escala do detalhe metálico escolhida na folha, no editor ou nos critérios, com textos, cotas, etiquetas e símbolos do mesmo tamanho no papel
- [ ] MET.22b Chapas de nó da treliça, suportes de terça e pontas dos contraventamentos, com o comprimento de corte (D-3162)
- [ ] MET.22c Ligação típica do detalhe verificada pelo motor da calculadora «Ligação metálica» (D-3160)
- [x] MET.22e «Gerar detalhamento» com o que detalhar: uma ligação e as vistas dela (padrão por tipo), peças, conjuntos ou chapas escolhidas, ou todas as chapas da obra (pedido de 25/12/2026). Com a folha por conjunto de peças: uma por folha em A4, A3 ou A2, ou várias em A2 ou A1
- [x] MET.22g Grupos de peças com nome (incluir, excluir, ocultar, bloquear, reexibir) e vistas de desenho por grupo, seleção, eixo ou região, com caixa de largura, altura e profundidade; escolhidas numa lista no «Gerar detalhamento» (pedidos de 25/12/2026)
- [x] MET.32 Posição dos perfis em relação à linha, como no Tekla: nove lugares, giro, deslocamentos, pontas e encostar noutra peça (pedido do Eng. Rodrigo,
  25/12/2026; D-3390)
- [ ] MET.22f Peças exatas (chapas, parafusos, chumbadores) no 3D do programa, como nas perspectivas das pranchas

**H. Segunda entrega**

- [ ] MET.23 Vigas, pilares e lajes mistos (Anexos L, M e N); incêndio (NBR 14323); vibração de piso (Anexo I); fadiga (Anexo H)

**I. Barra inteira por elementos finitos (pedido do Eng. Rodrigo, 25/12/2026)**

- [x] MET.24a Perfil em cascas (`aco/perfil_mef.py`): tensões, modos de flambagem com a altura da carga, colapso com imperfeição, tensão residual,
  escoamento e grandes deslocamentos, e solda alma-mesa do perfil soldado; conferido com solução exata, faixas finitas e fórmulas (D-3190)
- [x] MET.24b Na calculadora «Perfil metálico»: vista 3D com tensões, modos e colapso em cores, solda, comparação com a norma e memorial.
  Pronto com ok visual
- [x] MET.24c Dupla cantoneira, caixão com solda intermitente e solda do caixão, terça contínua, e carga concentrada com o comprimento de apoio
  (D-3191). Pronto com ok visual
- [x] MET.24d Colapso igual em qualquer máquina: sinal e base dos modos de flambagem fixos, e a onda das chapas nos dois sentidos na seção simétrica
