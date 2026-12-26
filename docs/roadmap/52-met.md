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
- Catálogo das ligações do Tekla (pedido do Eng. Rodrigo, 25/12/2026), em `docs/inventario/ligacoes-tekla.md`; um bloco por vez, na ordem:
- [x] MET.14g Vigas dos dois lados do apoio: pilar ou viga de apoio com uma viga de cada lado, na mesma conta (10 componentes) (D-3236)
- [ ] MET.14h Mísula, joelho e cumeeira: pórtico de galpão (6 componentes)
- [ ] MET.14i Ligação rígida com chapas de mesa: chapas nas mesas soldadas ou parafusadas, reforço da alma do pilar (9 componentes)
- [ ] MET.14j Contraventamentos: chapa no canto entre viga e pilar ou base, cruzamento do X, barra redonda com esticador (14 componentes)
- [ ] MET.14k Apoio por assento: viga sobre o pilar, cantoneira de assento, console (20 componentes)
- [ ] MET.14l Emendas de pilar, cantoneira e viga caixão: contínuas ou de topo (15 componentes)
- [ ] MET.14m Variantes da chapa simples: altura total, soldada na mesa, com enrijecedor, perfil T (26 componentes)
- [ ] MET.14n Bases reforçadas: com nervuras, de barra de seção variável, de apoio (8 componentes)
- [ ] MET.14o Tubos: pilar, diagonal, emenda e base de tubo redondo, quadrado e retangular (22 componentes)
- [ ] MET.14p Terças e perfil formado a frio: transpasse, luva, suporte e travamento (8 componentes)
- [ ] MET.14q Seção variável e torres: vigas e pilares de altura variável, diagonais no montante de cantoneira (12 componentes)
- [ ] MET.14r Chapa dobrada, joist, offshore e chapa embutida no concreto: pouco usadas no escritório (19 componentes)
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
- [x] MET.20i Fundação da barra «Pilar» e do montante, reações dos nós na planta de cargas, tabela de nós com colar e nome da peça no erro do pórtico
  (D-3430, D-3431)
- [x] MET.20j Molas da fundação no pé das barras de aço: sapata, bloco e tubulão sob a barra «Pilar», o montante e o pilar treliçado (D-3550)
- [x] MET.20k Placa de base com chumbadores ligada à fundação lançada: faces, altura e fck da sapata, do bloco ou do tubulão, com o pilar fora do centro (D-3551)
- [x] MET.20l Placa de base e chumbadores na prancha da sapata e do bloco sob pilar metálico (D-3552)
- [x] MET.20m Aviso na Central e na prancha do chumbador que bate na armadura da sapata ou do bloco; a armadura não muda (D-3553)
- [x] MET.20n Bases vizinhas na mesma fundação: cone, borda e pressão repartidos no meio (D-3554)
- [x] MET.20o Placa de base do pilar treliçado, do perfil U e da cantoneira, com a força das barras que chegam ao pé (D-3555)
- [x] MET.20p Placa de base e chumbadores na sapata detalhada com a viga alavanca, e a largura da viga no concreto da base (D-3556)
- [ ] MET.20r Flexão da placa de base pela chapa de nó do contraventamento, com a força até os chumbadores (D-3558); chapa de nó com seis chumbadores ou mais (D-3559)
- [x] MET.20s Sapata de divisa afastada da face do pilar metálico, para a placa de base e os chumbadores caberem dentro da divisa (D-3557)
- [x] MET.20t Chumbador contra a armadura da estaca que sobe no bloco (era MET.20q, número também usado pela AS.4) (D-3755)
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
- [x] MET.21k Rodada no TQS: sapata e bloco sob pilar em U e origem da carga menor no pórtico (D-3432, D-3433)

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
- [x] MET.29b Vigas dos dois lados do pilar na mesma conta nas ligações do projeto, com um detalhe só e os esforços da mesma combinação (D-3262)
- [x] MET.29d Viga na alma do pilar e viga em viga nas ligações do projeto e no 3D; vigas opostas de perfis ou níveis diferentes na mesma conta (D-3266)
- [x] MET.29c Ajustar sozinho o detalhe que não atende: «Ajustar até passar» engrossa solda, chapa e parafuso, só no que reprova, até a ligação atender (D-3264)
- [x] MET.28c Locação de bases pelas macros, peso e desenho da barra de treliça cortada, viga de pavimento inclinada e viga na alma do pilar U (D-3204 e D-3420)
- [ ] MET.28d Cantoneiras na alma pelas macros; ligação típica dos critérios na viga inclinada e no pilar U
- [ ] MET.25b Símbolo de solda (AWS A2.4) nas vistas dos conjuntos, `IfcElementAssembly` por conjunto no IFC e resistência das soldas lançadas (D-3200)
- [x] MET.28 Nome dos nós: os de mesma ligação com o mesmo nome (DET. 01, DET. 02…) nas plantas, elevações e cortes, e a quantidade no detalhe e no quadro de nós (D-3240 e D-3241)
- [x] MET.28b Escala do detalhe metálico escolhida na folha, no editor ou nos critérios, com textos, cotas, etiquetas e símbolos do mesmo tamanho no papel
- [x] MET.22b Chapas de nó da treliça e pontas dos contraventamentos, com o comprimento de corte e o nome dos nós (D-3400 e D-3401)
- [x] MET.22b2 Nó do meio do treliçado em K, cruzamento do X com calço e parafuso, e contraventamento em tubo com nome e solda de obra (D-3401 e D-3402)
- [x] MET.22b4 Chapa de nó do contraventamento mais curta, com o nó no eixo da viga, e verificada: Whitmore, flambagem e soldas, com aviso na Central (D-3403 e D-3404)
- [x] MET.22b5 Chapa de nó do contraventamento em tubo no pé do pilar, soldada também na chapa de base e livre dos chumbadores (D-3405)
- [x] MET.22b6 Pé maior na chapa de nó soldada numa borda só, e força mínima de 45 kN nas chapas de nó (D-3406)
- [x] MET.22b7 Dois tubos que se cruzam no mesmo plano: um inteiro e rasgado, o outro emendado pela chapa, com verificação (D-3407)
- [x] MET.22b8 Emenda do X de tubos fora do plano, com os dois comprimidos ao mesmo tempo (D-3408)
- [x] MET.22b9 Tubo com a parede no corte e as medidas dos rasgos na folha dos conjuntos
- [ ] MET.22b3 Suporte de terça nas pranchas (D-3162)
- [x] MET.22c Ligação típica do detalhe verificada pelo motor da calculadora «Ligação metálica» (D-3160)
- [x] MET.22e «Gerar detalhamento» com o que detalhar: uma ligação e as vistas dela (padrão por tipo), peças, conjuntos ou chapas escolhidas, ou todas as chapas da obra (pedido de 25/12/2026). Com a folha por conjunto de peças: uma por folha em A4, A3 ou A2, ou várias em A2 ou A1
- [x] MET.22g Grupos de peças com nome (incluir, excluir, ocultar, bloquear, reexibir) e vistas de desenho por grupo, seleção, eixo ou região, com caixa de largura, altura e profundidade; escolhidas numa lista no «Gerar detalhamento» (pedidos de 25/12/2026)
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
- [x] MET.24e Enrugamento da alma no perfil dobrado: o ponto de contato rola para a alma quando a dobra gira (D-3191)
- [x] MET.24f Tempo da barra por elementos finitos: terça contínua de três vãos de 309 s para 88 s (tangente exata, elementos elásticos sem camadas,
  Cholesky em frentes, os dois lados do colapso ao mesmo tempo)
