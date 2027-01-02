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
- [x] MET.6b Torção do pórtico, com o empenamento, nos pilares, treliças e terças, e nas vigas em caixão, cantoneira, T e altura variável; as outras vigas ficam com a AS.2l (D-4240)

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
- [x] MET.9j Chapa do suporte da terça: cálculo da chapa, da nervura, da solda, dos parafusos e da mesa da viga (`aco/suporte_terca.py`, D-3322)
- [x] MET.9k Vãos extremos da terça contínua com a chapa mais grossa, no edifício metálico (D-3323): opção na macro de terças; pórtico, peso,
  verificação, troca de perfis, 3D e IFC com o perfil de cada vão. Pronto com ok visual
- [x] MET.9l Suporte da terça no edifício metálico: verificação de cada suporte com os esforços do pórtico e a espessura da chapa escolhida
  sozinha ou por critério (`aco/suportes_do_edificio.py`, D-3324). Pronto com ok visual
- [x] MET.9m Suporte da terça como peça do modelo (D-3325): macro «Suporte de terça», «Importar ligações» com os suportes calculados, 3D, IFC, peso e
  prancha; a chapa mais larga que a mesa conta só com a largura soldada (D-3326)
- [x] MET.9n Nervura do suporte escolhida sozinha quando a chapa simples não passa, no cálculo e na macro (D-3327)
- [x] MET.9o Mesa ou parede de quem recebe o suporte da terça (viga I, banzo em U e tubo) sob o momento da chapa (D-3328)
- [x] MET.9p Chanfros na nervura do suporte: no alto e no canto das soldas, no 3D, na prancha, no cálculo e na importação (D-3329). Visual aprovado em 26/12
- [x] MET.9q Suporte da longarina no 3D, na prancha, no cálculo e na importação, com a chapa entre as mesas no pilar de lado para a parede (D-3775). Visual aprovado em 26/12
- [x] MET.9r Momento no plano da chapa do suporte: na mesa de quem a recebe ou, quando ela não aguenta, de volta na terça pelos parafusos (D-3776)
- [x] MET.9s Macro que passa de uma repetição para várias, ou volta, guarda as barras e os suportes da primeira; a barra que sai leva a ligação dela
- [x] MET.9t Torção que a chapa do suporte leva à viga, ao banzo ou ao pilar, e flexão da terça que segura a chapa no banzo em U de pé (D-3777)
- [x] MET.9u Momento da calha do beiral na chapa do suporte da terça, nos parafusos, na mesa da viga e na alma da terça (D-3778)
- [x] MET.9v Nervura central com chanfro na chapa do suporte da terça e da longarina, com os parafusos dos dois lados dela: cálculo, critério, 3D, prancha e importação (D-4070)
- [x] MET.9w Unir duas ou mais terças com transpasse: no apoio entra o transpasse do encontro, no meio do vão o perfil volta a ser corrido (D-4071)
- [x] MET.9x Suporte da terça e da longarina de tubo quadrado ou retangular, entre duas chapas, com parafusos passantes: cálculo, 3D, prancha e importação (D-4072)
- [x] MET.9y Suporte da terça em perfil I, pela mesa de baixo dela, com a ligação «viga sobre o apoio» da MET.14k: cálculo, 3D, prancha e importação (D-4073)
- [x] MET.9z Alma da viga dobrada por suportes de terça que se repetem ao longo dela: cada um conta só com a alma até o meio do caminho ao vizinho (D-4074)
- [x] MET.9aa Momento da calha do beiral no apoio da terça em perfil I: alma ou enrijecedor, parafusos, mesas e alma da viga; largura da alma que tomba corrigida também sem calha (D-4075)
- [x] MET.9ab Apoio da terça em perfil I sem enrijecedor comparado com o CYPE Connect: tombamento, com a telha e sucção (D-4076)
- [x] MET.9ab2 Resto da comparação com o CYPE Connect: carga acima do limite, força atravessada sem o momento, flambagem, enrijecedor, terça alta, terça que acaba no apoio e duas no apoio (D-4076)
- [ ] MET.9ac Terças, o que ficou: tração nos parafusos da terça em I, 1,3 a 2,1 vezes a do CYPE e a favor da segurança (D-4076); torção da calha em
  terça de altura variável; longarina em perfil I; tubo na cumeeira; parafuso passante recebido do Tekla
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
- [x] MET.13d Cortes e enrijecedores livres na calculadora, com o Morris: em qualquer barra ou chapa da ligação, na análise, no 3D, no detalhe em DXF e no memorial (D-3351)
- [x] MET.13e Cargas do caso em 3D na seção de corte de cada barra: normal, cortantes, fletores e torsor, na modelagem, na verificação, na animação e no memorial
- [x] MET.13f Mudar a carga clicando na seta, no arco ou no valor, no 3D da ligação, e reação nas barras presas depois de calcular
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
- [x] MET.14h Mísula, joelho e cumeeira: pórtico de galpão (5 componentes) (D-3350)
- [x] MET.14i Ligação rígida com chapas de mesa: chapas nas mesas soldadas ou parafusadas, tampa do pilar, reforço da alma do pilar (5 componentes) (D-3352, D-3353)
- [x] MET.14i2 Chapa de topo que leva momento: em outra viga, com chapas no lugar das mesas recortadas (111, 112) ou chapa frontal com nervura (65), e duas vigas com chapas de topo em cima do pilar (50) (4 componentes) (D-4034, D-4035)
- [ ] MET.14i3 Chapa de topo em outra viga e duas vigas com chapas de topo sobre o pilar: comparar com o CYPE Connect e macros no 3D
- [x] MET.14j Contraventamentos: chapa no canto entre viga e pilar ou base, cruzamento do X, barra redonda com esticador (14 componentes) (D-3354, D-3355, D-3356)
- [x] MET.14j2 Contraventamento com vigas dos dois lados do pilar, diagonais dos dois lados da base e chapa que contorna o pilar (58) (D-4020, D-4021)
- [ ] MET.14j3 Contraventamentos na macro do 3D: falta a chapa no canto entre viga e pilar ou base e a barra redonda com esticador (o cruzamento e a chapa em volta do pilar saíram na MET.38b)
- [ ] MET.14j4 Contraventamentos, o que ficou: nervuras na chapa (165), cantoneira entre a chapa e o pilar (57), medida sugerida que afasta a diagonal íngreme das porcas da chapa de topo
- [x] MET.14k Apoio por assento: cantoneira de assento, console, chapa grossa e viga por cima do pilar ou de outra viga (21 componentes) (D-3357, D-3358, D-3359)
- [x] MET.14k2 Assento: duas vigas na mesma tampa (39) e viga inclinada em console, chapa grossa e tampa do pilar (37) (D-4030, D-4031)
- [x] MET.14k3 Assento no 3D: macros da viga em assento e da viga sobre o apoio, e o assento calculado importado do nó do projeto (D-4032)
- [ ] MET.14k4 Assento, os raros: cantoneira dobrada no ângulo e furo oblongo (74, 75), grampos (36), chapa de topo sobre console (97, perfil HQ), dois perfis lado a lado (28); «Assento» e «Sobre o apoio» entre as ligações que «Ligar peças» oferece
- [ ] MET.14k5 Viga sobre o apoio como nó das ligações do projeto (esforços, cálculo e importação) e viga inclinada em console a partir do nó; desenho próprio da cantoneira de assento soldada, com os furos
- [x] MET.14l Emendas de pilar (talas por fora, por dentro ou dos dois lados, com calços, ou chapas de topo; contato entre as pontas) e de cantoneira (cobrejunta, chapas nas abas, traspasse) (D-4270, D-4271, D-4272)
- [x] MET.14l2a Emenda de pilar em viga caixão ou tubo retangular, o cálculo: chapas nas quatro faces (45), solda de topo na obra com orelhas de montagem (137) e chapas de topo (D-4273, D-4274)
- [x] MET.14l2b Duas cantoneiras com chapa no meio (152) e chapa divisória entre pilares (132), o cálculo (D-4275, D-4276)
- [x] MET.14l2c Travessas de perfis duplos (S85, 1046), o cálculo (D-4277)
- [x] MET.14l2d As emendas da MET.14l2 na calculadora: campos, notas e detalhe em DXF (MET.14l2a e MET.14l2b; as travessas ficam na MET.14l2g)
- [ ] MET.14l2e As emendas da MET.14l e da MET.14l2 no 3D e no nó do projeto
- [ ] MET.14l2f As emendas comparadas com o CYPE Connect
- [x] MET.14l2g As travessas de perfis duplos (MET.14l2c) na calculadora: campos, detalhe em DXF e a nota da arruela em cunha no U
- [x] MET.14l2h Travejamento de perfis duplos no modelador: chapa entre as costas, chapa ou cantoneira dobrada por fora, soldadas ou parafusadas, na biblioteca, na conta da barra e nas pranchas (D-4278)
- [ ] MET.14m Variantes da chapa simples: altura total, soldada na mesa, com enrijecedor, perfil T (26 componentes)
- [ ] MET.14n Bases reforçadas: com nervuras, de barra de seção variável, de apoio (8 componentes)
- [ ] MET.14o Tubos: pilar, diagonal, emenda e base de tubo redondo, quadrado e retangular (22 componentes)
- [ ] MET.14p Terças e perfil formado a frio: transpasse, luva, suporte e travamento (8 componentes)
- [ ] MET.14q Seção variável e torres: vigas e pilares de altura variável, diagonais no montante de cantoneira (12 componentes)
- [ ] MET.14r Chapa dobrada, joist, offshore e chapa embutida no concreto: pouco usadas no escritório (19 componentes)
- [x] MET.15 Rigidez da ligação (momento × rotação, classe e valor para o pórtico) e flambagem das chapas (D-3230, D-3231)

**E. Cobertura metálica sobre o edifício**

- [ ] MET.16 Vento em cobertura pela NBR 6123:2023: pressão externa, interna e sucção local
  _Em parte (29/12/2026): pronto no edifício do tipo «Metálica» (MET.21c2, 21e, 21m, 21n e AS.4p; `analitico/vento_cobertura.py`). Falta a cobertura
  metálica sobre o edifício de concreto, onde `ligado` devolve falso._
- [ ] MET.17 Treliça de cobertura (N.7) com cargas das terças, esforços e verificação das barras; troca do perfil direto no resultado
  _Em parte (29/12/2026): pronto no edifício do tipo «Metálica» (macro de tesoura da MET.20d, verificação e troca de perfil da MET.21a, 21b e 21g).
  Falta levar à cobertura sobre o edifício de concreto, a partir da N.7._
- [ ] MET.18 Terças e contraventamentos no modelo; reações da cobertura nos pilares do pórtico de concreto
  _Em parte (29/12/2026): terças e contraventamentos prontos no edifício do tipo «Metálica» (MET.20d, 20e e 21i). Falta a cobertura sobre o edifício
  de concreto e a reação dela nos pilares._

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
- [x] MET.20r Barra emendada em linha sem pilar na emenda sai como não verificada, na Central e no relatório (D-3730)
- [x] MET.20k Placa de base com chumbadores ligada à fundação lançada: faces, altura e fck da sapata, do bloco ou do tubulão, com o pilar fora do centro (D-3551)
- [x] MET.20l Placa de base e chumbadores na prancha da sapata e do bloco sob pilar metálico (D-3552)
- [x] MET.20m Aviso na Central e na prancha do chumbador que bate na armadura da sapata ou do bloco; a armadura não muda (D-3553)
- [x] MET.20n Bases vizinhas na mesma fundação: cone, borda e pressão repartidos no meio (D-3554)
- [x] MET.20o Placa de base do pilar treliçado, do perfil U e da cantoneira, com a força das barras que chegam ao pé (D-3555)
- [x] MET.20p Placa de base e chumbadores na sapata detalhada com a viga alavanca, e a largura da viga no concreto da base (D-3556)
- [x] MET.20r Flexão da placa de base pela chapa de nó do contraventamento, com a força até os chumbadores (D-3558); chapa de nó que contorna o chumbador do meio e desce até a placa, com seis chumbadores ou mais (D-3559)
- [x] MET.20s Sapata de divisa afastada da face do pilar metálico, para a placa de base e os chumbadores caberem dentro da divisa (D-3557)
- [x] MET.20x Sapata associada com o pilar metálico na divisa: afastada da face dele, também centrada na resultante (D-3758)
- [x] MET.20y Pé de pilar espelhado no mesmo detalhe da base, girado 180°, e pés com vãos um pouco diferentes separados pela chapa de nó (D-3759)
- [x] MET.20z A nervura e a travessa da placa de base dão lugar à chapa de nó lançada no mesmo pé (D-4500)
- [x] MET.20za Na calculadora, a ponta da barra do contraventamento com cor de «fora da conta» e «Chumbador B1» na etiqueta da força
- [x] MET.20zb Cálculo da base com a chapa de nó junto das nervuras ou da travessa rasgada (D-4501)
- [x] MET.20zc No 3D, sem o cordão do rasgo que não encosta na chapa de nó inclinada em planta, e a chapa de nó retangular ou sem solda na placa acima da placa de base (D-4502)
- [x] MET.20zd Na conta da base, sem o filete do rasgo com a chapa de nó a mais de 30° em planta (D-4501)
- [x] MET.20ze O aviso da nervura que dá lugar à chapa de nó diz quando ela não se solda na placa de base, que fica sem reforço desse lado (D-4502)
- [ ] MET.20zf Na calculadora e no memorial da base, o aviso de penetração parcial na solda da chapa de nó que chega ao pilar fora de 60° a 120° (D-3350)
- [ ] MET.20zg Barra que bate na travessa da placa de base, que hoje só avisa; `agrupar` com tolerância nas medidas do pilar de altura variável
- [x] MET.20t Chumbador contra a armadura da estaca que sobe no bloco (era MET.20q, número também usado pela AS.4) (D-3755)
- [x] MET.20u Distância do chumbador à mesa do pilar medida até o ponto mais próximo dela, também ao lado da ponta (D-3756)
- [x] MET.20v Chapa de nó lançada pelo projetista no pé do pilar: soldada na placa de base e na conta dela (D-3757)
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

- [x] AS.9a Fechamentos: telha de aço e termoacústica na cobertura, telha, painel Wall, placa cimentícia, Glasroc X e painel isotérmico na parede,
      steel deck e painéis numa área, com chapas cortadas, peso, avisos, 3D, IFC e lista (pedido do Eng. Rodrigo, 26/12/2026; D-3580 a D-3583).
      Pronto com ok visual
- [x] AS.9b Prancha de telhamento e paginação das paredes, chapas recortadas, cortes e a lista de chapas na emissão (D-3586, D-3587). Pronto com ok visual
- [x] AS.9c Arremates: cumeeira, rufos, cantos e contorno das aberturas no 3D, no IFC e na lista, com peso (D-3584). Pronto com ok visual
- [x] AS.9m Calha do beiral, suportes, pingadeira e condutores no modelo e na prancha de telhamento (D-3589). Pronto com ok visual
- [x] AS.9n Uma terça de cada lado da cumeeira, com o contraventamento preso nelas (D-3588). Pronto com ok visual
- [x] AS.9o Calha entre duas águas, com as terças afastadas para ela e uma escora embaixo (D-3902). Pronto com ok visual
- [x] AS.9p Peso da calha cheia e torção na conta da terça do beiral (D-3900)
- [x] AS.9q Suporte da calha escorado também na longarina do alto da parede (D-3901). Pronto com ok visual
- [x] AS.9r Telha como trava ao giro da terça do beiral, por critério do edifício (D-3903)
- [x] AS.9d Abertura na cobertura (corte das terças, travessas, barrotes, gola, vento) e telha translúcida em faixas (D-3904 e D-3905)
- [x] AS.9s Abertura no steel deck e nos painéis de piso: chapas, carga, laje mista, viga mista e prancha (D-3906 a D-3909). Pronto com ok visual
- [x] AS.9u2 [validação] Ligação do contorno dos vãos da cobertura (cantoneira parafusada nas almas) no relatório «Perfis de aço», e o estado da ligação do requadro nas folhas do piso (D-4040). Pronto com ok visual
- [x] AS.9u3 Torção que a ligação do contorno do vão causa na terça e no barrote de apoio: segurada pela própria cantoneira ou, se ela não aguenta, verificada no apoio (D-4041)
- [x] AS.9u4 [validação] A cantoneira do contorno do vão no 3D («Importar ligações» e macro «Cantoneira nas almas»), nos detalhes, na chapa desenvolvida e na lista de material (D-4042). Pronto com ok visual
- [x] AS.9u5 [validação] Parede e guarda-corpo na borda dos vãos do piso e da cobertura, por lado, na macro da abertura: a carga chega ao requadro, às terças, às vigas e às ligações (D-4043). Ok visual do Rodrigo em 26/12
- [x] AS.9u6 [validação] Força horizontal no guarda-corpo e vento na parede acima da cobertura: flexão de lado e torção da peça da borda, das vizinhas e da cantoneira (D-4044). Ok visual do Rodrigo em 26/12
- [x] AS.9u7 [validação] Flecha de lado e movimento no alto da borda dos vãos, com a força horizontal em serviço (D-4045). Ok do Rodrigo em 26/12, com o limite vão/250
- [x] AS.9u8 Viga de aço com quebra em planta: torção da borda dos vãos e das cargas dela, junto com a flexão, e flecha de lado (D-4046)
- [x] AS.9u9 Ligação das pontas da viga verificada com a torção da borda dos vãos e da quebra em planta, nas «Ligações do projeto» (D-4047). Vale também na viga em viga, do requadro do piso
- [x] AS.9x Vão que corta a terça que servia de escora do contraventamento: aviso, e a escora da macro não atravessa o vão; carga e perfil postos à mão ficam quando o pórtico muda; vão do tamanho da área do piso (D-4049)
- [x] AS.9x2 O painel da abertura na cobertura diz, ao lançar ou mover o vão, qual escora do contraventamento ele corta (D-4049)
- [x] AS.9t Fixadores da telha pela sucção do vento: arrancamento, rasgamento e tração do parafuso, com quantos bastam por telha (D-4050)
- [x] AS.9v Telha à flexão entre as terças e as longarinas: momento, esmagamento no apoio, flecha e pessoa, com a espessura ou o vão que atendem (D-4130)
- [x] AS.9f Laje de steel deck: carga nas vigas e barras de apoio, fôrma na concretagem, laje mista em serviço (NBR 8800:2024, Anexo N) e catálogo do
  fabricante na tela ou por CSV (D-3675 a D-3678). Pronto com ok visual
- [x] AS.9g Viga mista com pinos (NBR 8800:2024, Anexo L): concretagem sem escora, interação parcial, flecha, pinos no 3D, no IFC, na lista e na
  prancha (D-3679 a D-3682). Pronto com ok visual
- [x] AS.9h Viga mista ao longo das nervuras do steel deck: pinos na onda baixa, carga das vigas que chegam na concretagem, planta dos pinos e cortes C e D
  (D-3800 a D-3803). Pronto com ok visual
- [x] AS.9l1 Viga mista: contraflecha (também nas outras vigas de aço), sugerida pelo programa, e viga escorada até a cura (D-4120 e D-4121)
- [x] AS.9l2 Vibração do piso de steel deck com o caminhar de pessoas (NBR 8800:2024, Anexo I, D-4124)
- [x] AS.9l3 Viga mista contínua ou de ponta rígida: a laje no momento positivo e o perfil sozinho no apoio (NBR 8800:2024, L.1.1.2 d; D-4126 a D-4128)
- [x] AS.9l5 Viga mista contínua: barras da laje sobre os apoios na prancha e, nos perfis de mesa larga, na resistência (NBR 8800:2024, L.2.4 e L.2.5) (D-4229). Pronto com ok visual
- [x] AS.9i Carga concentrada e punção na laje de steel deck, com a armadura de distribuição (D-4122)
- [x] AS.9i2 Carga concentrada do steel deck nas vigas de apoio, no pórtico e no balanço da laje (D-4123)
- [x] AS.9i3 Carga concentrada do steel deck nas sapatas, blocos, brocas e terças contínuas (D-4129)
- [x] AS.9i4 Carga concentrada do steel deck nos pilares e nas vigas de concreto armado (D-4220, D-4221)
- [x] AS.9i5 Carga concentrada do steel deck no radier, nos tubulões e na interação solo-estrutura (D-4222, D-4223)
- [x] AS.9i6 Carga concentrada do steel deck nas vigas protendidas e nos consolos (D-4224, D-4225)
- [x] AS.9i7 Carga concentrada do steel deck na flecha e na fissuração das vigas de concreto e na planta de cargas (D-4226, D-4227)
- [x] AS.9i8 Piso repetido com steel deck diferente em cada ocorrência: flecha e fissuração das vigas de concreto pela ocorrência que mais pede (D-4228)
- [x] AS.9i9 Barras metálicas soltas apoiadas em viga de concreto: o peso e as cargas delas entram no ELU da viga (pelo pórtico), mas não na flecha nem na fissuração (pela grelha)
- [x] AS.9l4 Cantoneira usada como viga sob laje de steel deck: a verificação olha só a carga lançada na barra e sai com aproveitamento zero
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
- [x] MET.30b Editor das peças metálicas: criar vista e corte novos a partir do modelo; refazer a peça mantendo o que foi editado
- [x] MET.30c Editor das peças metálicas: mover livremente as tags e as linhas de chamada geradas; tags que leem espessura, marca e dimensão da peça; mais ferramentas de solda
- [x] MET.30d Editor das peças metálicas: cortes criados do mesmo tamanho dos da folha; moldura em cada vista ao passar o mouse e, no botão direito, as propriedades da vista (título, escala, o que ela mostra)
- [x] MET.30e Editor das peças metálicas: largura da interrupção e quanto da peça comprida aparece (mm dela ou a peça inteira), nas propriedades da vista
- [x] MET.30f Editor das peças metálicas: vistas de cima e de frente vinculadas (mesma escala, mesmo começo e mesma interrupção)
- [x] MET.30g Editor das peças metálicas: «Corte de seção» em qualquer ponto da peça, com a caixa de escopo dando a profundidade da vista
- [x] MET.30h [validação] O trecho horizontal do símbolo de solda vai a qualquer lugar com a ponta parada na solda; o símbolo da base e o do pino se arrastam inteiros. Pronto, ok visual do Eng. Rodrigo em 28/12/2026
- [x] MET.31 Exportar para CNC: NC no padrão DSTV de perfis e chapas e DXF das chapas, como o Tekla e o Advance Steel (pedido do Eng. Rodrigo,
  25/12/2026; D-3270 e D-3271). Pronto, ok visual do Eng. Rodrigo em 25/12/2026
- [x] MET.31b CNC: linhas de dobra (KA) da chapa dobrada e lista MIS (`.xsr`) (D-3272 e D-3273). Pronto,
  conferido no Tekla, ok visual do Eng. Rodrigo em 25/12/2026
- [x] MET.28 Macros de ligação na vista de trabalho: placa de base, chapa de topo, chapa simples na alma, emendas, chapa de nó e enrijecedores,
  com os perfis cortados e refeitas sozinhas (pedido do Eng. Rodrigo, 25/12/2026; D-3203 e D-3204). Pronto com ok visual
- [x] MET.29 Ligações do projeto: criar a de qualquer nó, com os perfis e os esforços do pórtico já na calculadora; grupos sugeridos de nós de mesmos perfis e
  esforços parecidos, com um detalhe só; «Importar ligações» para o 3D (pedido do Eng. Rodrigo, 25/12/2026; D-3260 a D-3263)
- [x] MET.29b Vigas dos dois lados do pilar na mesma conta nas ligações do projeto, com um detalhe só e os esforços da mesma combinação (D-3262)
- [x] MET.29d Viga na alma do pilar e viga em viga nas ligações do projeto e no 3D; vigas opostas de perfis ou níveis diferentes na mesma conta (D-3266)
- [x] MET.29g Raio do canto do recorte da viga no 3D, na prancha (com a chamada das medidas do recorte) e no CNC, como arco (D-3263)
- [x] MET.29g2 Raio do canto do recorte na comparação das peças em «Numerar peças»; a ficha gravada sem o raio vale como canto vivo
- [x] MET.29g3 Recortes, com o raio, na comparação da viga com peça soldada no modelo
- [x] MET.29h Nó de treliça nas ligações do projeto e no 3D: grupos dos nós iguais, normais do pórtico em cada barra e a chapa de nó com o mesmo detalhe calculado (D-3267)
- [x] MET.29j Dupla cantoneira no nó de treliça: diagonais, montantes e banzo, nas ligações do projeto, na macro «Chapa de nó» e no 3D (D-3268)
- [x] MET.29k Dois U laminados pelas costas: perfil do catálogo, verificação pela NBR 8800 e nó de treliça na conta, na macro «Chapa de nó» e no 3D (D-3269)
- [x] MET.29l Tubos no nó de treliça: redondo, quadrado e retangular, rasgados e soldados na chapa, na conta, no detalhe em DXF e no 3D (D-3520)
- [x] MET.29i Viga em perfil U na alma do pilar ou em outra viga, com chapa simples nas costas, na conta, nas ligações do projeto e no 3D (D-3521)
- [x] MET.29m Banzo ou pilar em tubo no nó de treliça: chapa soldada na parede do tubo redondo, quadrado ou retangular, na conta, nas ligações do projeto, no detalhe em DXF e no 3D (D-3522)
- [x] MET.29e Copiar ligação com base em outra e várias vezes, com mestre e escravas: a mudança da mestre refaz as escravas (pedido do Eng. Rodrigo, 25/12/2026;
  D-3470 e D-3471)
- [x] AS.3 Biblioteca de ligações do escritório: o detalhe guardado com o tipo e os perfis entra sozinho em outras obras, no 3D e nas ligações do projeto
  (lista do Advance Steel, pedido do Eng. Rodrigo de 25/12/2026; D-3540 e D-3541)
- [x] AS.3b Guardar como modelo a ligação montada à mão, com chapas, parafusos e soldas soltos, e repeti-la onde os mesmos perfis se encontram do mesmo jeito,
  também girada ou espelhada (D-3542 a D-3546)
- [x] AS.3c Guardar na biblioteca o detalhe diferente de cada lado do pilar (MET.29d)
- [x] MET.29f Pôr no grupo uma ligação que já existe, comandos da ligação no botão direito e a escrava dentro da ligação do projeto pela lista (D-3470 e D-3471)
- [x] MET.29n Detalhe do nó de treliça com ponto de trabalho, triângulo de inclinação e a ponta rasgada do tubo, pelas convenções do manual do SENAI
- [x] MET.29o Chapa de nó, rasgos e começo das barras em múltiplos de 5 mm, para fora, na conta, no DXF e no 3D, como critério da ligação
- [x] MET.29p Parede do banzo ou pilar em tubo pela NBR 16239, no lugar da EN 1993-1-8: resistências, limites do tubo e solda da chapa (D-3522)
- [x] MET.29q NBR 16239 nos demais tubos: parede do montante da escada marinheiro e do poste da helicoidal, no lugar da EN 1993-1-8, e curva de flambagem do tubo
  laminado a quente ou aliviado, por critério (D-3712, D-3716, D-3814 e D-4420)
- [x] MET.29r Solda do degrau e do braço no montante da escada marinheiro pela NBR 16239, 6.1.5: comprimento efetivo e perna maior na macro (D-3712)
- [x] MET.29s Arco da gaiola no montante pela NBR 16239: largura efetiva da solda (Tabela A.3) e parede do montante (Tabela 22) (D-3712)
- [x] MET.29t Diagonais e montantes em tubo no banzo de duas cantoneiras ou de dois U, com a chapa parafusada no banzo, na conta, no detalhe em DXF e no 3D (D-4421)
- [x] MET.29u Vigas U dos dois lados do apoio na mesma conta, com as costas do mesmo lado ou giradas 180°, na lista, na calculadora e no 3D (D-4422)
- [x] MET.29v Viga que chega ao topo do pilar, na cobertura: chapa de topo que não passa dele, com o pilar cortado na conta, lido do modelo e no campo da calculadora (D-4423, resolve a D-3265)
- [x] MET.29w Nó de treliça na cumeeira e onde o banzo de duas peças muda de inclinação: as duas metades param no nó e a chapa passa a força inteira, na conta, na calculadora, no detalhe em DXF e no 3D (D-4460)
- [x] MET.29x Nó de treliça no apoio: a conta mede onde o montante ou o pilar acaba e o trata com o topo solto, o perfil I que acaba no nó sobe até passar a chapa, o banzo mais largo que o vão entre as mesas para na ponta delas, e tubos soldados convivem com o banzo parafusado (D-4461)
- [ ] MET.29y Nó de treliça no topo do apoio em tubo, com tampa e a parede perto da ponta, e no topo do apoio de duas peças, com a ponta solta
- [ ] MET.29z Nós de treliça, o que ficou: duas ou mais nervuras vizinhas no poste; fabricação do tubo na calculadora de barras avulsa; chapa de
  fechamento no topo do pilar como peça da ligação
- [x] MET.29c Ajustar sozinho o detalhe que não atende: «Ajustar até passar» engrossa solda, chapa e parafuso, só no que reprova, até a ligação atender (D-3264)
- [x] AS.9u1 Encontros do requadro (peças de contorno de um vão no piso) nas «Ligações do projeto»: só as pontas que se apoiam
- [x] MET.28c Locação de bases pelas macros, peso e desenho da barra de treliça cortada, viga de pavimento inclinada e viga na alma do pilar U (D-3204 e D-3420)
- [x] MET.28d Cantoneiras na alma pelas macros e no «Importar ligações»; ligação típica dos critérios na viga inclinada e no pilar U (D-3421)
- [x] MET.28k Chapas dos dois lados da alma na ponta recortada, para a viga em viga resistir à torção (D-4048)
- [x] MET.28m [validação] Viga em U ou em tubo com chapa de topo ou soldada direto no apoio, na calculadora, no detalhe em DXF, nas ligações do projeto e no 3D (D-4370). Ok visual em 27/12/2026
- [x] MET.28n [validação] Chapas da alma recortada com a viga inclinada, na calculadora, no detalhe em DXF e no 3D; o recorte da viga inclinada passa a livrar a mesa do apoio (D-4371). Ok visual em 27/12/2026
- [x] MET.28o [validação] Viga inclinada nas «Ligações do projeto», com os esforços do pórtico nos eixos dela e a ida ao 3D (D-4373); o recorte da viga inclinada de altura variável livra a mesa do apoio e aparece no 3D (D-4372). Ok visual em 27/12/2026
- [x] MET.28p Comparar com o CYPE Connect a chapa de topo da viga em tubo, da viga U e da viga inclinada na alma de outra viga (D-4370 e D-4373)
- [x] MET.28q Torção da viga U com chapa de topo ou soldada: o empenamento que chega à ligação não depende do trecho de viga modelado (D-4374)
- [x] MET.28r A mesma continuação na ligação da barra em I com torção (Mx) e nas bases de pilar em I e U (D-4375)
- [x] MET.28r2 [validação] Opção «Travada contra a torção» na chapa de topo e na viga U soldada (D-4374). Ok visual em 28/12/2026
- [x] MET.28r3 A viga recortada sem chapas na alma não continua além do corte; com chapas, continua (D-4379)
- [x] MET.28s [validação] Viga inclinada em pilar, na mesa ou na alma, com chapa de topo ou soldada: calculadora, «Ligações do projeto», detalhe em DXF e 3D (D-4376). Ok visual em 28/12/2026
- [ ] MET.28t Viga inclinada, o que ficou: comparar com o CYPE Connect na alma do pilar e com chapas de reforço; choque entre chapa de topo e outro
  tipo no lado oposto da alma; ponta da viga de pavimento inclinada e esconsa; «Recorte no encontro» que não acha o apoio da viga alta toda acima;
  cantoneiras com vigas dos dois lados no CYPE (D-4200)
- [x] MET.28e Cantoneiras soldadas na calculadora, no detalhe e no «Importar ligações»; motivo da ligação típica que não coube (D-3422)
- [x] MET.28f Chapa de topo em viga com viga na calculadora, com a viga recortada nos elementos finitos (D-3670)
- [x] MET.28g Filas de parafusos não alinhadas com vigas de alturas muito diferentes nos dois lados, na calculadora e no 3D (D-4200)
- [x] MET.28g2 Comparar com o CYPE Connect a chapa de topo e a cantoneira soldada em viga com viga (D-3422 e D-3670)
- [x] MET.28h Raio do canto do recorte também nas cantoneiras e na chapa de topo em viga com viga, no 3D, na prancha e no CNC (D-3263)
- [x] MET.28i Raio do canto do recorte no envio ao Tekla, sem mudar o que se lê de volta (D-3263)
- [x] MET.28l Raio do recorte no Tekla também no perfil U e com o arco junto da mesa, a 1,25 mm dela pelo menos (D-3263)
- [x] MET.28j [validação] Alça do comprimento da cantoneira no desenho («Ligar peças», MET.36), com a cota que se digita, e as cotas dos parafusos das duas abas (D-3423). Pronto com ok visual
- [x] MET.25b Resistência das soldas lançadas com os esforços do pórtico, símbolo de solda (AWS A2.4) nas vistas dos conjuntos e `IfcElementAssembly` por conjunto no IFC (D-3410 a D-3412). Pronto com ok visual
- [x] AS.8 «Listas e lotes» das peças de aço: busca por propriedade salva com nome, peso e centro de gravidade da seleção (também no 3D), lote e fase por peça e
  lista de material em planilha `.xlsx` (pedido do Eng. Rodrigo, 25/12/2026; D-3640 e D-3641). Ok visual em 26/12/2026
- [x] AS.8b Cores por lote ou fase no 3D, lote no painel Propriedades e na lista das pranchas, parafusos por lote, buscas no template do escritório (D-3642 e D-3643). Pronto com ok visual
- [x] AS.8c Cada vão da viga e cada lance do pilar na cor do lote dele, nos dois 3D e na planta (D-3643 e D-3644). Pronto com ok visual
- [x] MET.25c Soldas lançadas no processamento global, na Central de avisos e no relatório dos perfis; força da mesa da viga nos enrijecedores (D-3413). Pronto com ok visual
- [x] MET.25d Solda do enrijecedor com o desconto do que a mesa e a alma do pilar resistem sozinhas (NBR 8800, 5.7; D-3414) e com a viga de altura variável (D-3415)
- [x] MET.25e Critério «Soldas» no mapa de cores: cordões no 3D e a pior solda de cada peça na planta. Pronto com ok visual
- [x] MET.25f Alma do pilar no nó: cisalhamento do painel entre as mesas das vigas (NBR 8800, 5.7.7; D-3417), medidas mínimas do enrijecedor (5.7.9.5; D-3416) e solda dele na mesa inclinada do pilar de altura variável (D-3418)
- [x] MET.25g Chapa de reforço e enrijecedor diagonal na alma do pilar (NBR 8800, 5.7.7.2 e 5.7.7.3; D-3419) e resistência do próprio enrijecedor (5.7.9.1 a 5.7.9.4; D-3920). Pronto com ok visual
- [x] MET.25h [validação] Chapa de reforço com a borda na inclinação do pilar de altura variável (D-3921) e contra a instabilidade da alma (NBR 8800, 5.7.6.4; D-3922); força das mesas das vigas no pilar sem enrijecedor (5.7.2 a 5.7.6; D-3923). Pronto com ok visual
- [x] MET.25i [validação] Chapa de topo do pilar como enrijecedor da mesa de cima da viga (NBR 8800, 5.7.9; D-3924) e mísula na força das mesas (D-3925). Pronto com ok visual
- [x] MET.25j [validação] Macro que lança a chapa de reforço da alma do pilar no 3D, com a solda e os enrijecedores encurtados até ela (NBR 8800, 5.7.7.2; D-3926 e D-3927). Pronto com ok visual
- [x] MET.25k Resistência da solda da mesa inclinada da mísula no pilar, na chapa de ligação e na mesa da viga (NBR 8800, 6.2.5; D-3928 e D-3929)
- [x] MET.25l Resistência das soldas da alma da mísula na mesa dela, na viga e no pilar ou na chapa de ligação (NBR 8800, 6.2.5; D-4000)
- [x] MET.25m Ponta da mesa da mísula em bisel, rente ao pilar ou à chapa: opção do joelho e da cumeeira, no 3D, na solda, na prancha da chapa, no CNC e no IFC (D-4001)
- [x] MET.25n [validação] Viga com mísula na alma do pilar, no eixo de menor inércia: a macro «Viga soldada» lança a mísula, e a aba «Soldas» verifica a solda da mesa, a flexão da alma e o enrijecedor por trás (D-4002)
- [x] MET.25o [validação] Viga sem mísula soldada direto na alma do pilar: a aba «Soldas» verifica a flexão e a punção da alma, a largura efetiva da mesa e o enrijecedor por trás (D-4003)
- [x] MET.25p [validação] Viga ou mísula por chapa de topo na alma do pilar: a aba «Soldas» verifica a alma puxada pelos parafusos e empurrada pela mesa, e o enrijecedor por trás (D-4004)
- [x] MET.25q Viga por chapa de topo soldada na alma do pilar, sem parafusos: opção na macro, e a aba «Soldas» verifica a alma, a chapa e os filetes junto da mesa que puxa (D-4005)
- [x] MET.25r Parede do pilar de tubo retangular com a viga soldada nela (direto, com mísula ou por chapa de topo soldada): flexão com a compressão do pilar, punção e largura efetiva da mesa (D-4006)
- [x] MET.25s [validação] Chapa de topo parafusada na parede do pilar de tubo, viga no tubo redondo, viga de tubo ou Ue na alma do pilar e mísula dos dois lados na viga muito inclinada (D-4007 a D-4009)
- [x] MET.25t [validação] Ponta da viga I, H, U ou Ue recortada na curva do pilar de tubo redondo: 3D, prancha com o raio e o fundo, arquivo de CNC e cordões da solda (D-4008)
- [x] MET.25u [validação] Chapas de ligação nas mesas da viga, parafusadas ou soldadas, recortadas na curva do pilar de tubo redondo: 3D, prancha com o raio, CNC e aba «Soldas» pela NBR 16239, Tabela 21 (D-4390 e D-4391)
- [x] MET.25v Parede do tubo, redondo ou retangular, com a chapa em pé soldada sozinha (chapa simples ou de nó): aba «Soldas» pela NBR 16239, Tabelas 21 e 22, e a perna da macro que não rompe antes da chapa (D-4392)
- [x] MET.25w [validação] Chapas nas mesas da viga no pilar de tubo retangular ou quadrado, parafusadas ou soldadas: 3D e aba «Soldas» pela NBR 16239, Tabela 22 (D-4393)
- [ ] MET.25x Viga em pilar de tubo, o que ficou: força em cada chapa com uma de cada lado da alma; chapa de través em viga de tubo; perna automática
  da «Chapa de nó»; mísula no tubo redondo; viga de tubo redondo na parede; h/b e esbeltez da viga de tubo (Tabela 7)
- [ ] MET.25y Mísula e soldas, o que ficou: detalhe típico da chapa de topo entre duas barras; reforço da calculadora no 3D; bisel na chapa lançada à
  mão; `centro_de_massa.centro` na viga muito inclinada com recorte de mesa; viga inclinada do pavimento 10 mm mais curta na fabricação que no 3D
- [x] MET.41 [validação] Símbolo + da solda no centro de gravidade do conjunto, um por conjunto, no 3D e nas vistas de trabalho; apagar o símbolo separa as peças. Pronto com ok visual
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
- [x] MET.22b10 Rasgos dos tubos no 3D, no IFC e no CNC (D-3750)
- [x] MET.22b11 Chapas de nó do contraventamento menores: ponto de trabalho junto da viga, solda e folgas menores, medidas de 5 em 5 mm e o pilar com a excentricidade (D-3751 e D-3752)
- [x] MET.22b3 Suporte de terça nas pranchas (D-3162): feito na MET.9m e na MET.22h
- [x] MET.22h [validação] No 3D com as peças exatas, a ponta típica sai cortada também na viga inclinada e no perfil com a outra ponta lançada; suportes de terça e de longarina com nome «DET. XX», quadro e detalhe próprios (D-3241). Pronto com ok visual
- [ ] MET.22i Fabricação e 3D, o que ficou: troca de perfil e volta das peças medidas no notebook (`tools/bench/medir_pecas_exatas.py`, meta de 50
  ms); cor por peça no lote com perfil dobrado; as duas chamadas iguais da terça em tubo numa só; arquivo do projeto com IFC grande; zero do tubo
  redondo no CNC
- [x] MET.22c Ligação típica do detalhe verificada pelo motor da calculadora «Ligação metálica» (D-3160)
- [x] MET.22e «Gerar detalhamento» com o que detalhar: uma ligação e as vistas dela (padrão por tipo), peças, conjuntos ou chapas escolhidas, ou todas as chapas da obra (pedido de 25/12/2026). Com a folha por conjunto de peças: uma por folha em A4, A3 ou A2, ou várias em A2 ou A1
- [x] MET.22g Grupos de peças com nome (incluir, excluir, ocultar, bloquear, reexibir) e vistas de desenho por grupo, seleção, eixo ou região, com caixa de largura, altura e profundidade; escolhidas numa lista no «Gerar detalhamento» (pedidos de 25/12/2026)
- [x] MET.22f Peças exatas (perfis cortados, chapas, parafusos, chumbadores e grout) no 3D do programa, como nas perspectivas das pranchas, e o nome de cada nó e de cada base («DET. 01», «Base 01»)
- [x] MET.22f2 As peças exatas aparecem em 6 s, e não em 22 s, na primeira vez no edifício de 4.718 parafusos
- [x] MET.22f3 Medida das peças exatas no notebook: aparecem em 22 s e não em 51 s no prédio de 495 vigas, e o giro com elas e com os nomes dos nós fica perto de 60 quadros por segundo
- [x] MET.32 Posição dos perfis em relação à linha, como no Tekla: nove lugares, giro, deslocamentos, pontas e encostar noutra peça (pedido do Eng. Rodrigo,
  25/12/2026; D-3390)
- [x] MET.32b [validação] Encostar também a viga metálica do pavimento, inclusive inclinada, de eixo quebrado e em pavimento que se repete (D-3391). Pronto com ok visual
- [x] MET.32c Encostar a barra inclinada em apoio de várias partes (dupla cantoneira, viga partida pelos pilares) sem entrar em nenhuma (D-3392)
- [x] MET.32d Encostar a viga do pavimento, à direita e à esquerda, em apoio de várias partes sem entrar em nenhuma (D-4190)
- [x] MET.32e A viga horizontal de eixo quebrado como apoio de «Encostar» (D-4191)
- [x] MET.32f A viga inclinada de eixo quebrado como apoio de «Encostar» (D-4192)
- [x] AS.2 Marcas fixas das peças de aço: «Numerar peças» guarda a marca no projeto, com prefixo por função, peça principal escolhida, aviso do que
  mudou depois de numerado e comparação de duas peças (pedido do Eng. Rodrigo, 25/12/2026; D-3490 a D-3492). Pronto com ok visual
- [x] AS.2b Marca digitada à mão, aviso na Central de avisos e no «Gerar detalhamento», e nome fixo dos nós, das bases e das torres (D-3493 e D-3494).
  Pronto; ok visual de 26/12/2026
- [x] MET.34 Ajuste de perfis e chapas como no Advance Steel: estender, recorte no encontro, SCU e enrijecedor no SCU, copiar, copiar com ajuste e espelhar
  (pedido do Eng. Rodrigo, 25/12/2026; D-3460 a D-3462)
- [x] MET.34b Boca de lobo do tubo (D-3460); cópia polar e girar em 3D das peças de aço
- [x] MET.34c Gabarito 1:1 da ponta do tubo: o desenvolvimento em DXF («Exportar para CNC») e na prancha, quando pedido (D-3464)
- [x] MET.34d Boca de lobo da viga do pavimento em tubo; gabarito do tubo que está num conjunto soldado; recorte no encontro com o perfil curvo (D-3465 e
  D-3466). Ok visual de 27/12/2026
- [x] MET.42 Recorte na ponta do perfil (dente, encurtar, inclinar), corte no plano do SCU e a viga que atravessa o apoio (D-4400). Ok visual de 27/12/2026
- [x] MET.42b Recortar chapa por forma e em volta de outra peça, com abertura no meio, e o lado da chapa em bisel ou meia-esquadria no encontro (D-4401). Ok visual de 27/12/2026
- [x] MET.42c Dividir, unir e cortar peça com ligação, solda ou altura variável, com «Dividir perfil» e «Unir perfis» na barra Ajuste (D-4402). Ok visual de 27/12/2026
- [x] MET.42d Abertura na alma do perfil, redonda ou retangular, uma ou várias, pelo clique no ponto (D-4403). Ok visual de 27/12/2026
- [x] MET.42e Resistência do perfil na seção da abertura da alma: momento, cortante, os dois juntos e o tê comprimido (D-4404)
- [ ] MET.42f Abertura na alma, o que ficou: laje na viga mista; reforço da abertura; perfil U; flecha; carga da laje reconhecida pela origem; itens
  do AISC Design Guide 2 conferidos no exemplar impresso (D-4404); abertura em pilar do pavimento e em altura variável
- [ ] MET.42g Recorte e ajuste, o que ficou: chanfro da mesa; dividir perfil curvo; «Ajustar a ponta» pelo início sem arrastar o enrijecedor; dividir
  a viga em cima do apoio com «Viga sobre o apoio»; dividir ou juntar chapas levando as peças do grupo de parafusos
- [x] AS.2c Nomes dos nós, das bases e das torres conferidos com IFC de obra, e aviso do detalhe típico quando só a espessura de uma chapa muda (D-3495 e
  D-3496). Pronto; ok visual de 26/12/2026
- [x] AS.2d IFC revisado atualiza o edifício: as peças que continuam ficam com a marca, os nomes, os desenhos e as cargas; a janela mostra o que mudou (D-3970 a
  D-3973). Pronto; ok visual de 26/12/2026
- [x] AS.2e IFC exportado do Advance Steel: perfis extrudados com cortes e aberturas, marca do campo `Reference`, e leitura em menos de um minuto (D-3974 a D-3976)
- [x] AS.2f Edifício lido do IFC: pilar no nível em que nasce, com o apoio dele, viga inclinada com as duas alturas e nome dos pavimentos do arquivo (D-3977 e D-3978)
- [x] AS.2g Treliças, terças, U e cantoneiras do IFC no 3D do programa (D-3979)
- [x] AS.2h Lugar da peça do IFC com o eixo da seção não perpendicular ao da peça
- [x] AS.2i Treliças, terças, balanços e anéis do IFC como barras do modelo, no pórtico (D-4160 a D-4163)
- [x] AS.2j Peças do IFC apoiadas face com face, montante entre duas diagonais, vigas curvas em planta e anel de viga (D-4164)
- [x] AS.2n Marca de fábrica da peça de aço ao clicar: no alto das Propriedades e em cima da peça no 3D, com as iguais num clique (D-4168)
- [x] AS.2k Pilar de aço preso no lado da viga: reconhecido na leitura do IFC, na consistência, no pórtico e na grelha, com a excentricidade (D-4165)
- [x] AS.2l Torção do pórtico, com o empenamento, na verificação das vigas de aço, e aviso na leitura do IFC do pilar com o pé bem acima da base (D-4166)
- [x] AS.2m Peça do IFC feita de vários perfis soldados que não é pilar nem viga (escada, treliça inteira): uma barra por perfil, no pórtico e no 3D (D-4167)
- [x] AS.2o Nome da peça soldada do IFC nas listas pela forma dela: escada, treliça ou avulsa (D-4169)
- [x] AS.2p Peso dos degraus e das outras chapas soldadas da peça do IFC como carga permanente nas barras dela, atualizado na revisão do arquivo (D-4470)
- [x] AS.2s A peça que muda muito de comprimento de uma revisão do IFC para a outra (de 6 para 4 m) continua a mesma, com as cargas do usuário; avisos de carga a conferir
- [x] AS.2q Na revisão do IFC, a carga do usuário e a articulação ficam na ponta delas quando o arquivo passa a dar a barra a partir da outra ponta
- [x] AS.2r Barra mudada ou apagada no programa antes de girar ou mover o edifício continua assim na revisão seguinte do IFC, na peça soldada de vários perfis
- [x] AS.2t Peso das chapas soldadas também na peça do IFC de um perfil só, e na chapa corrida, repartido entre as barras em que um nó partiu o perfil (D-4470)
- [x] AS.2u Chapa solta no meio de duas longarinas, na peça do IFC: metade do peso em cada uma, com qualquer giro do edifício (D-4470)
- [x] AS.2w [validação] Marca própria (PF1, PF2…) do perfil principal dos conjuntos soldados, com um desenho só para os perfis iguais de conjuntos
  diferentes, também no CNC (pedido do Eng. Rodrigo, 01/01/2027; D-4570)
- [ ] AS.2x Marca própria também nos perfis secundários soldados e nas barras das treliças (continuação da AS.2w)
- [ ] AS.2v Barra quase de prumo da peça soldada, mudada no programa num edifício girado, volta a ser a do arquivo se a peça também mudar nele (caso
  raro, com aviso)
- [x] AS.2y IFC de fabricação do Tekla detalhado por inteiro: parafusos, furos e soldas lidos, um detalhe para cada ligação diferente, fachadas, quatro
  perspectivas, barras dobradas, o corte de cada perfil dos conjuntos soldados e a lista de material no fim (D-4580 a D-4582)
- [x] AS.2y2 Apontamentos do Eng. Rodrigo no detalhamento lido do Tekla: códigos pela função, detalhes em quatro quadrantes, linhas de concordância, o
  escondido em tracejado, perspectivas em 1/100 na mesma folha, localização uma vez por folha de pilares, parafuso comprido e a treliça e o meio banzo na
  posição da obra; peça parafusada sai solta (D-4583 a D-4585)
- [x] AS.2y3 Vistas dos detalhes de ligação a 8 mm uma da outra (pedido do Eng. Rodrigo, 01/01/2027)
- [x] AS.2z «Gerar detalhamento» da estrutura modelada no programa na forma aprovada na obra do Tekla: ligações em quatro quadrantes, códigos
  pela função (PM.1, pm1) e quatro perspectivas em 1:100 (pedido do Eng. Rodrigo, 01/01/2027; D-4586)
- [x] AS.2z2 Perspectiva do detalhe: linha de encontro entre chapas e perfis e entre chapas, e raio de fora nos perfis dobrados (pedido do Eng. Rodrigo, 01/01/2027)
- [x] AS.2z3 Uma folha para cada tipo de desenho da estrutura metálica, na sequência da obra aprovada (pedido do Eng. Rodrigo, 01/01/2027)
- [x] AS.2z4 As duas diagonais do X na elevação, base e chumbador na folha da locação e perspectivas na maior escala que couber (apontamentos do Eng. Rodrigo, 01/01/2027)
- [x] AS.2z5 Base em quatro quadrantes, ondas das telhas nas vistas dos fechamentos e caixas dos tipos de detalhe no «Gerar detalhamento» (pedidos do Eng. Rodrigo, 01/01/2027)
- [x] AS.2z6 Fixações típicas das telhas e do Isofachada pelos manuais da Kingspan e bordas do steel deck pelos modelos do escritório (pedidos do Eng. Rodrigo, 02/01/2027)
- [x] AS.2z7 Detalhes típicos das telhas e do Isofachada com as figuras dos manuais, borda do steel deck até a ponta da mesa, cortes do Isofachada refeitos e 74 detalhes na biblioteca de típicos (pedidos do Eng. Rodrigo, 02/01/2027)
- [x] AS.7 Trabalho em chapas como no Advance Steel: dividir, juntar, dobrar, chanfro de canto e de solda, furo oblongo, ampliar e encolher
  (pedido do Eng. Rodrigo, 25/12/2026; D-3530 a D-3532)
- [x] AS.7b Furo escareado, furo livre num ponto, grupo circular de parafusos e uma seção em cada direção na chapa com dobras não paralelas
  (D-3533 e D-3534)
- [x] AS.7c Furo oblongo no perfil e na chapa de ligação (D-3535)
- [x] AS.7d [validação] Furos, parafusos e chumbadores na mesma ferramenta: a partir de um ponto (centro ou canto), em um retângulo e polar, em perfis e
  chapas; um tipo vira o outro nas propriedades; cotas dos furos na ficha do perfil sem ligação (D-3536)
- [x] AS.7e [validação] Mudar a distribuição de um grupo já lançado (linhas, passos, círculo) nas propriedades, e a ferramenta «Furos e parafusos» no 3D,
  na face apontada (D-3537)
- [ ] AS.7f Resistência da ligação com furo alongado e furo do perfil na vista em linhas

**H. Segunda entrega**

- [ ] MET.23 Vigas, pilares e lajes mistos (Anexos L, M e N); incêndio (NBR 14323); vibração de piso (Anexo I); fadiga (Anexo H)

**I. Barra inteira por elementos finitos (pedido do Eng. Rodrigo, 25/12/2026)**

- [x] MET.24a Perfil em cascas (`aco/perfil_mef.py`): tensões, modos de flambagem com a altura da carga, colapso com imperfeição, tensão residual,
  escoamento e grandes deslocamentos, e solda alma-mesa do perfil soldado; conferido com solução exata, faixas finitas e fórmulas (D-3190)
- [x] MET.24b Na calculadora «Perfil metálico»: vista 3D com tensões, modos e colapso em cores, solda, comparação com a norma e memorial.
  Pronto com ok visual
- [x] MET.24c Dupla cantoneira, caixão com solda intermitente e solda do caixão, terça contínua, e carga concentrada com o comprimento de apoio
  (D-3191). Pronto com ok visual
- [x] AS.1 Conferir o modelo de aço: choques entre perfis, chapas e parafusos, peças repetidas, soltas ou sem ligação, e parafusos sem pega, perto da
  borda ou sem espaço para a chave; lista com o lugar no 3D e «Ignorar» (pedido do Eng. Rodrigo, 25/12/2026; D-3480 e D-3481). Pronto com ok visual
- [x] AS.1b Conferir o modelo de aço: choque do aço com o concreto (D-3482), peças lidas de IFC, parafusos em viga de aço inclinada, uma linha na
  Central e a pergunta ao emitir folha da estrutura metálica com casos abertos. Pronto com ok visual
- [x] MET.24d Colapso igual em qualquer máquina: sinal e base dos modos de flambagem fixos, e a onda das chapas nos dois sentidos na seção simétrica
- [x] MET.24e Enrugamento da alma no perfil dobrado: o ponto de contato rola para a alma quando a dobra gira (D-3191)
- [x] MET.24f Tempo da barra por elementos finitos: terça contínua de três vãos de 309 s para 88 s (tangente exata, elementos elásticos sem camadas,
  Cholesky em frentes, os dois lados do colapso ao mesmo tempo)
- [x] AS.5 Escada metálica reta com patamares e guarda-corpo sobre vigas e longarinas, como macros: degraus de chapa ou de grade, pé e topo ligados, cargas
  no pórtico, verificação do degrau, do montante e do corrimão (pedido do Eng. Rodrigo, 25/12/2026; D-3630 a D-3635). Pronto com ok visual
- [x] AS.6 Piso metálico de grade ou de chapa xadrez sobre as vigas, como macro: peças, aberturas com rodapé, fixação, peso, cargas nas vigas e vão
  verificado (D-3660 a D-3664).
- [x] AS.5b Ligações do degrau e da base do montante verificadas, com o que falta avisado na Central, e corrimão de 92 cm nas escadas (D-3636 a D-3638). Pronto
  com ok visual
- [x] AS.6b Piso metálico: nervuras de barra chata ou de cantoneira soldadas embaixo da chapa xadrez, com a seção e o espaçamento sugeridos até o vão
  atender, no 3D, na lista, no peso e na prancha da peça com a solda (D-3665 a D-3667)
- [x] AS.6c Piso metálico: requadro automático da abertura larga, com barras de viga a viga e travessas nas bordas cortadas, no pórtico, com o perfil
  sugerido e a chapa parafusada das pontas verificada (D-3740 a D-3742)
- [x] AS.6d Piso metálico: guarda-corpo por cima do piso, em volta das aberturas e nas bordas livres, com o piso recortado só nos montantes (D-3743 a D-3745)
- [x] AS.6e Piso metálico: abertura poligonal e circular, com o rodapé que acompanha a borda (curvo na circular), o requadro e o guarda-corpo em volta
  do retângulo dela e o raio cotado na prancha (D-3746)
- [x] AS.6f Piso metálico: encontros das peças. Os grampos de peças vizinhas não se sobrepõem, a peça da ponta não se emenda na última viga (D-3747), a cantoneira
  da nervura não entra no requadro em tira estreita (D-3748) e o guarda-corpo aceita a abertura oblíqua ou circular encostada na borda.
- [x] AS.6g Piso metálico: o parafuso do grampo longe da ligação da ponta do requadro, com lugar para a porca e a chave (D-3749), e o canto do rodapé do
  guarda-corpo com uma chapa encostada na outra
- [x] AS.6h Piso metálico, encontros antigos: o grampo fora do rodapé do guarda-corpo ao longo da abertura e a chapinha do tamanho que o parafuso pede (D-3668);
  o parafuso do montante e o do grampo longe da ligação do requadro e da viga do pavimento, também quando ela é lançada depois, e as placas dos montantes
  separadas no canto (D-3669)
- [x] AS.6i Piso metálico, encontros que faltavam: a chave do parafuso do montante na viga U de mesa de 50 mm (D-4431), a viga lançada depois do piso com as nervuras e os
  parafusos (D-4432), a travessa do requadro junto da viga de concreto (D-4430), e o piso grande que se refaz na metade do tempo
- [x] AS.6j Piso metálico: a borda da abertura rente à junta vai até a peça do outro lado dela (D-4433); o requadro de perfil trocado à mão sobe e desce com o piso (D-4434); aviso do
  grampo perdido ao lançar a ligação (D-4435); os furos e o aço dados à mão nas chapas ficam quando o piso se refaz (D-4436); o montante do guarda-corpo fora da ponta recortada da viga
  (D-4437); e o piso gerado uma vez só ao se refazer (D-4438)
- [x] AS.6k Piso metálico: a abertura de viés com guarda-corpo não perde mais carga do piso (D-4439), e a viga de aço do pavimento que acaba no requadro se apoia nele no
  pórtico, na grelha da planta e na consistência (D-4510)
- [ ] AS.6l Piso metálico: viga do pavimento que passa pelo requadro sem acabar nele; a reação dela no perfil sugerido; ligação viga × requadro
  automática; balanço no requadro que segura outra viga
- [x] AS.5c Escada metálica: verificação da placa do pé e da ligação do topo, com a força do guarda-corpo (D-3639)
- [x] AS.5d Escada metálica: corrimão também a 70 cm e 30 cm em nível além das pontas, com o balanço na conta (D-3720)
- [x] AS.5f Escada metálica: longarina travada pelos degraus como partida (D-3631, decisão do Eng. Rodrigo em 26/12/2026)
- [x] AS.5g Escada metálica: degraus conferidos como contenção lateral das longarinas, em força e rigidez, e as duas longarinas juntas (D-3721 e D-3722)
- [x] AS.5i Escada metálica: a força do corrimão pelas longarinas, degraus e travessas, conferida por modelo de cascas, e valores de partida que atendem a 1,0 kN/m (D-3723)
- [x] AS.5e Escada metálica: torção do guarda-corpo na viga de apoio de aço (I, U, Ue e tubo) e de concreto, com força axial e flexão lateral, também em balanço (D-3724 e D-3725)
- [x] AS.5k Escada metálica: chegada numa viga de viés; montante na alma do U; força ao longo da escada na placa do pé; vão menor que 0,75 m com dobra no meio; traseira do 1.º degrau
  (D-3726 a D-3729)
- [x] AS.5h Degrau de grade: a escada metálica passa a soldar as frentes à longarina ou às chapas laterais, como a conta supõe (D-3636)
- [x] AS.10 Escada marinheiro com gaiola, presa na parede, nas vigas e longarinas ou num pilar: modelo, listas, peso nos apoios e verificação (D-3710 a D-3713)
- [x] AS.10b Escada helicoidal metálica com poste central: modelo, listas e verificação (D-3714 a D-3717)
- [x] AS.10d Escada helicoidal: ligação da chegada no piso de cima e as forças dela no piso de baixo e no de cima (D-3718 e D-3719). Pronto com ok visual
- [x] AS.10c Escada marinheiro: força de quem sobe no perfil que a segura (flexão, alma e mesa) e solda da travessa no pilar (D-3810 a D-3812)
- [x] AS.10e Escada marinheiro: travessa que alcança as mesas do pilar alto e escada fora do eixo do pilar
- [x] AS.10f Escada marinheiro: parede do pilar em tubo ou U sob a travessa e torção dos perfis que a seguram (D-3813, D-3814)
- [x] AS.11b [validação] Escadas na biblioteca por categoria (pedido do Eng. Rodrigo, 27/12/2026: macros de escada como no Advance Steel): reta, marinheiro e
  helicoidal com figura, código, procura, favoritas, padrões do usuário e a instrução de cada clique; a em L e a em U entram depois do ok da AS.11a. Pronto com ok visual
- [x] AS.10g Escada marinheiro: flecha dos perfis e pilar treliçado inteiro com quem sobe, e solda do braço direto no perfil (D-3815 a D-3817)
- [x] AS.10h A opção «Fixada» da escada marinheiro volta a «Na parede», e as escadas gravadas com o texto da calha abrem certo
- [x] AS.11a Escada metálica em L e em U, com patamar sobre pilaretes, guarda-corpo contínuo e verificação (D-4340 a D-4342)
- [x] AS.11b2 [validação] A escada em L (1005) e a em U (1006) na biblioteca por categoria, com figura e instrução de cada clique; na planta, a altura aparece no painel
  de todas as escadas. Pronto com ok visual
- [x] AS.11b3 [validação] A escada de longarina central (1013 e 1014), a de três lances (1015 e 1016) e o guarda-corpo (1017 e 1018) na biblioteca por categoria,
  com figura e instrução de cada clique; o guarda-corpo pede as peças em que se apoia e o Enter o cria
- [x] AS.11j Escada de três lances: aviso quando o terceiro lance ou o segundo patamar cruza a menos de 2,10 m sobre o primeiro (D-4349)
- [x] AS.11k Piso do patamar da escada em L e em U com a força concentrada de 2,5 kN (D-4446)
- [x] AS.11l Travessas e vigas do patamar com a força concentrada de 2,5 kN (D-4448)
- [x] AS.11m Troca de perfis e lista de perfis com a força concentrada do patamar da escada (D-4449)
- [x] AS.11o [validação] Troca de perfis: a proposta avisa as ligações que deixam de atender com os perfis novos
- [x] AS.11n [validação] Guarda-corpo e escada helicoidal sem choques: o rodapé se recorta na placa do montante, a travessa da helicoidal sai em boca de lobo e o montante da chegada
  acaba debaixo dos dois corrimãos (D-3818). Pronto com ok visual
- [x] AS.11p [validação] Guarda-corpo sem choques nos cantos em planta, no joelho da escada e na viga de concreto; o corrimão mais baixo segue contínuo no canto (D-3819). Pronto com
  ok visual
- [ ] AS.11q Escada em L com o guarda-corpo numa linha só (a viga do patamar fica 28 mm fora da longarina do segundo lance); trecho de rodapé sem montante entre o canto e uma dobra; uma
  marca e um gabarito para as travessas iguais da helicoidal; boca de lobo da travessa no Tekla
- [ ] AS.11r Escadas e guarda-corpo, o que ficou: guarda-corpo sobre piso metálico espelhado com 4 chapas do lado trocado, e espelhar as barras do
  piso levando a macro dele; choque de 10 mm da chapa de trás do último degrau com a grade recortada; furo a 7 mm da borda na emenda da longarina;
  relevo da chapa xadrez no espelhar (D-4443)
- [x] AS.11c Outros degraus na escada metálica: cantoneiras de apoio, chapa dobrada com espelho fechado e madeira (D-4343 a D-4345)
- [x] AS.11d Escada de longarina central e pé com cantoneiras parafusadas; o chumbador do pé não encosta na longarina inclinada (D-4346 e D-4347)
- [x] AS.11e Escada com dois patamares e patamar sem pilaretes, preso no edifício (D-4348 e D-4349)
- [x] AS.11f Guarda-corpo na escada de longarina central, preso nas pontas dos degraus, com a força no corrimão no degrau e no tubo (D-4444 e D-4445)
- [x] AS.11h Longarina central com guarda-corpo em viga de concreto: borda da viga e chumbadores do topo com a torção do corrimão (D-4447)
- [x] AS.11i Escada de longarina central e guarda-corpo dela espelhados se refazem do lado certo, pela regra da D-4243
- [x] AS.11g Tipos de degrau do catálogo do Advance Steel: U dobrado, Z, bandeja com concreto e chapa xadrez (D-4440 a D-4443)
- [x] MET.24g Ligação das duas cantoneiras no vão, com um parafuso ou soldada, pelas forças da malha (D-3440). Pronto com ok visual
- [x] MET.20p Flexão dos perfis no edifício: Cb = 1 no balanço e, no pilar, o comprimento até quem o segura de lado (D-3509)
- [x] AS.1c Conferir o modelo de aço: parafusos lidos de IFC (D-3483), sólidos do arquivo que não fechavam e as peças de fora na pergunta da emissão
- [x] AS.1d Furo da laje em volta do pilar de aço: não se abre, a laje fica encostada no perfil (D-3484, decisão de 26/12/2026)
- [x] AS.1e Conferir o modelo de aço: chumbadores lidos de IFC e parafuso do modelo que prende chapa lida de um arquivo (D-3485)
- [x] MET.20q Barras emendadas em linha: flexão e flecha pela linha inteira (D-3508)
- [x] MET.20s Flecha da barra que passa por cima dos pilares, vão a vão, com o balanço dos dois lados (D-3731)
- [x] MET.20t Flecha entre os apoios certos: peças soltas no meio do vão, barra por cima de outras vigas e linha que troca de função (D-3731)

**J. Perfis com a geometria real (pedido do Eng. Rodrigo, 25/12/2026)**

- [x] MET.33 [validação] Raios entre alma e mesa, mesa inclinada do U, pontas e dobras em toda representação dos perfis: 3D, vistas, cortes, folhas,
  DXF, IFC e calculadoras (D-3450). Pronto com ok visual
- [x] MET.33b Tesouras paramétricas da cobertura (`trelicas_cobertura`) com os mesmos raios; na calculadora de ligação, a mesa inclinada do U e a
  ponta arredondada das abas
- [x] MET.36 Ligar peças clicando em ordem e Enter, e mudar a ligação no desenho, como no Advance Steel (pedido do Eng. Rodrigo, 26/12/2026): alças que puxam a
  chapa com as linhas de parafusos se refazendo ao vivo, cotas que se digitam no lugar e − e + de linhas e colunas, no plano e no 3D (D-3840 a D-3842). Pronto com ok visual
- [x] MET.36b No desenho: clicar na solda e mudar a perna, choques em vermelho durante o arraste, acrescentar enrijecedor sem sair do 3D (D-3843). Pronto com ok visual
- [x] MET.36c Enrijecedor: o cursor prende nas mesas da viga inclinada e da de altura variável que chegam, e a posição se digita na cota do desenho, do começo ou do fim da peça (D-3844). Pronto com ok visual
- [x] MET.36d A alça da posição prende nas mesas, na alma e no meio, como o cursor (D-3846); enrijecedor avulso na peça de altura variável (D-3845); perna de uma
  solda só, com a caixa «Só esta» (D-3843). Ok visual do Eng. Rodrigo em 27/12/2026
- [x] MET.38 [validação] Biblioteca de ligações por categoria, como no Advance Steel (pedido do Eng. Rodrigo, 26/12/2026): 51 figuras em 9 categorias; a linha de
  comando pede os perfis na ordem, recusa o que não serve e o último clique cria
- [x] MET.38c [validação] Código fixo de cada ligação, procura por código ou nome, favoritas e padrões do usuário dentro de cada categoria (pedidos do
  Eng. Rodrigo, 26/12/2026)
- [x] MET.38b [validação] Macros no 3D para as três que só a calculadora tinha: chapas nas mesas da viga, cruzamento em X e chapa em volta do pilar na horizontal (D-4290 a D-4292)
- [ ] MET.38b2 Chapas nas mesas no 3D, o que ficou: tampa do pilar com a chapa de cima por cima dela, reforço da alma do pilar e mesas da viga soldadas direto no pilar
- [x] MET.38d [validação] Mais ligações do Advance Steel e do Tekla (pedido do Eng. Rodrigo, 27/12/2026): 43 modelos novos, 94 ao todo; na placa de base,
  nervuras, travessas e barra de cisalhamento; na chapa simples, chapa de mesa a mesa, enrijecedor atrás da alma e travas (D-4320)
- [x] MET.38e [validação] Cálculo das chapas novas da MET.38d na calculadora «Ligação metálica»: nervuras, travessas e placa de cisalhamento em cruz na base; chapa
  de mesa a mesa, enrijecedor atrás da alma e travas na chapa simples (D-4320 a D-4322)
- [x] MET.38e2 Comparar com o CYPE Connect a base com nervuras e a chapa de mesa a mesa (D-4322)
- [x] MET.38f [validação] Macros que faltavam na biblioteca: tampa de perfil, tubos com chapa rasgada e com chapas sanduíche, duas vigas no mesmo apoio (uma chapa de cada
  lado ou uma só que atravessa o tubo) e a ponta em bisel da diagonal da alma do joelho (D-4350 a D-4353). A emenda de pilar com talas e calços é da MET.14l
- [x] MET.38f2 Cálculo do tubo parafusado na chapa de nó (de um lado ou sanduíche) e da chapa que atravessa o tubo, na aba «Soldas» (D-4354, D-4355)
- [x] MET.38f3 Penetração total nas pontas da diagonal do joelho e chanfros dela na conta (D-4353)
- [ ] MET.38f4 Rasgo no pilar lançado em planta (D-4352); bisel da diagonal no Tekla (D-4353); o joelho entre duas barras sai na prancha com o nome de contraventamento
- [ ] MET.38f5 Diagonal do joelho afastada do canto na conta da alma: a faixa que ela não cruza conferida sozinha (D-4356)
- [ ] MET.38g Ligações do escritório (AS.3) como mais uma categoria da biblioteca
- [ ] MET.38h Conta do tubo achatado, e um segundo programa para conferir o tubo parafusado
- [ ] MET.38i Comparar com o CYPE Connect as travessas, a placa em cruz, o enrijecedor atrás da alma e as travas (D-4322)
- [x] MET.39 Tirante flexível de barra redonda (pedido do Eng. Rodrigo, 27/12/2026): série no catálogo, botão nas duas ribbons, macros, tração na
  barra e na rosca, e em cada combinação afrouxa o que ficaria comprimido (D-4300 a D-4302)
- [x] MET.39b [validação] Chapa de ponta e esticador do tirante no 3D, nas pranchas, na lista de material e na verificação, a partir da calculadora (MET.14j; D-4303)
- [x] MET.39c [validação] Cabo de aço no catálogo dos tirantes flexíveis, com laço, esticador, manilha e chapa de olhal no 3D, nas pranchas e na verificação (D-4304 e D-4305)
- [x] MET.37 Folhas metálicas pelo projeto de exemplo e pelo manual do SENAI, um elemento de cada vez (pedido do Eng. Rodrigo, 26/12/2026): viga, pilar,
  conjunto, tesoura com banzos em U, chapa, chumbador, contraventamento, base e plantas aprovados; faltam o ok das elevações e da perspectiva (D-3830)
- [ ] MET.37b Terça, escada e telhas nas folhas pelo exemplo e pelo manual, depois dos ramos do suporte da terça, da escada e do telhamento
- [ ] MET.37c Folhas metálicas, o que ficou: banzo e cantoneiras em U otimizados juntos; mão das cantoneiras espelhadas; viga de rolamento, calhas,
  arruela cônica e presilhas
- [x] MET.37d [validação] Montante do apoio da tesoura com o perfil do banzo, em U aberto para dentro, e canto com os banzos em chanfro (pedido do Eng. Rodrigo, 01/01/2027; D-4600)
- [x] MET.37e [validação] Treliça de banzos em U com chapas de nó (gusset): opção da tesoura para todos os nós e ligação 812 da biblioteca, por cliques no banzo e nas barras do nó (pedidos do Eng. Rodrigo, 01/01/2027; D-4601)
- [x] MET.37f [validação] Variação da chapa de nó no banzo em U: duas chapas no alinhamento das abas, com as cantoneiras afastadas; ligação 813 da biblioteca e opção da tesoura (pedido do Eng. Rodrigo, 01/01/2027; D-4602)
- [x] MET.37g [validação] Resistência das chapas de nó e das soldas da treliça de banzos em U, solda do canto do montante do apoio e presilhas entre as cantoneiras de costas (pedido do Eng. Rodrigo,
  01/01/2027; D-4603 a D-4606)
- [x] MET.40 Caixa cinza da ligação, como no Advance Steel (pedido do Eng. Rodrigo, 27/12/2026): as 12 arestas em volta das chapas, dos parafusos e dos chumbadores
  aparecem com o mouse sobre a ligação ou com uma peça dela escolhida, na vista de trabalho e nas janelas 3D; o clique na caixa escolhe a ligação inteira. Pronto com ok visual
- [x] MET.40b As caixas das ligações ficam guardadas entre um comando e outro: em 990 ligações, a primeira passagem do mouse depois de cada comando cai de
  121 para 23 ms na nuvem; roteiro `tools/bench/medir_met40.py`, a repetir no notebook
- [x] MET.40c A face sob o mouse sai de um índice das faces: em 990 ligações (616 mil faces), a busca cai de 56–86 ms para 3–5 ms na nuvem. No
  notebook, a caixa aparece em 15 a 21 ms (mediana)
- [x] MET.39d Reações das fundações com os tirantes frouxos e, no X, com a força inteira na diagonal que puxa: sapatas, blocos, tubulões, brocas, radier,
  interação solo-estrutura, recalques e combinações da planta de cargas (D-4301)

**K. Perfis especiais no lançamento (AS.4, pedido do Eng. Rodrigo de 25/12/2026: ferramentas do Advance Steel)**

- [x] AS.4a [validação] Dupla cantoneira e caixão de dois U ou Ue dobrados no edifício: séries no lançamento e nas macros, 3D com os dois perfis
  reais, pórtico, verificação com as chapas e a solda que a conta supõe, pranchas, IFC e CNC por perfil solto (D-3500 a D-3502). Corte dos tubos
  e caixões vazado nas pranchas. Pronto com ok visual
- [x] AS.4b [validação] Perfil I soldado de altura variável, lançado como barra (coluna ou viga de pórtico): as medidas se digitam, a mesa de fora
  pode ficar reta, 3D e pranchas com a inclinação real, pórtico em trechos, verificação pelo Anexo G, pesos e IFC (D-3503). Pronto com ok visual
- [x] AS.4c [validação] Perfil curvo (calandrado): janela «Curvar perfil» com flecha ou raio e lado, pórtico sobre o arco, verificação com os
  efeitos da curvatura, 3D, vistas, IFC e pranchas com corda, flecha, raio e desenvolvimento (D-3505 a D-3507). Pronto com ok visual
- [x] AS.4f [validação] Perfil curvo completo: marquise em balanço, ligações nas pontas, terças, contraventamento, correntes e mãos-francesas
      automáticos sobre o arco, e CNC da barra reta antes da calandra (D-3505 a D-3507)
- [x] AS.4m Perfil curvo no Tekla: vai como peça curva nativa, volta e se atualiza (D-3732). Conferido no Tekla com `tools/bench/tekla_curvos.py`
- [x] AS.4u Cortes das ligações nas pontas do perfil curvo no Tekla (D-3732), na ida, na volta e no reenvio. Conferido no Tekla com
      `tools/bench/tekla_curvos_cortados.py`
- [x] AS.4g Barras retas emendadas em linha: feito no MET.20q e no MET.20t (D-3508, D-3731)
- [ ] AS.4d Dupla cantoneira: espaçadoras como peças; perfis compostos no Tekla, que hoje ficam fora do envio, com aviso. A chapa de nó (MET.29j) e os
  dois U laminados (MET.29k) estão feitos
- [x] AS.4e [validação] I de altura variável no joelho e na cumeeira da calculadora «Ligação metálica», na placa de base (calculadora e 3D), no detalhe e
  no CNC, em três chapas (D-3690, D-3691). Pronto com ok visual
- [x] AS.4h [validação] Joelho e cumeeira como macro no 3D, com perfil constante e de altura variável, mísula de chapas, pranchas e CNC do pórtico
  inteiro (D-3691, D-3692). Pronto com ok visual
- [x] AS.4i [validação] Joelho e cumeeira nas «Ligações do projeto»: ângulos, alturas e esforços lidos do modelo, e o detalhe calculado na macro do 3D (chapas, mísula,
  enrijecedores, parafusos e soldas); aviso na Central enquanto o do 3D não tiver cálculo aceito (D-3693). Pronto com ok visual
- [x] AS.4j [validação] Emenda, chapa de topo, viga soldada e chapa simples no I de altura variável, na calculadora, no 3D, no detalhe em DXF e nas «Ligações do
  projeto» (D-3694 a D-3696). Pronto com ok visual
- [x] AS.4k [validação] Joelho com viga dos dois lados do pilar, de altura constante ou variável, na calculadora, no 3D, no detalhe em DXF e nas «Ligações do
  projeto» (D-3697). Pronto com ok visual
- [x] AS.4l [validação] Base do pilar de altura variável calculada a partir das «Ligações do projeto»: seção do pé, esforços do pórtico e ida ao 3D (D-3960)
- [x] AS.4o [validação] Tesoura de banzo curvo: telhado «Arco de banzo curvo» na macro, com o banzo superior numa peça só (o inferior também, quando paralelo),
  terças e contraventamento sobre ele, verificação, pranchas e lista de material pelo desenvolvimento (D-3736)
- [x] AS.4q [validação] Chapa de nó no banzo curvo: borda no arco, barras cortadas na folga da face curva, pranchas, lista e nó de treliça das ligações do
  projeto pela tangente (D-3738)
- [x] AS.4r [validação] Nó do apoio da tesoura de banzo curvo: o tubo entra rasgado na chapa, o perfil I fecha o canto com a chapa de topo, e o montante ou o
  pilar cresce até cobrir a ligação (D-4060); chapa do contraventamento da cobertura no plano da tangente (D-4061, D-4062)
- [x] AS.4s [validação] Canto da treliça de banzo em perfil I calculado: chapa de topo e chapa de nó na mesma análise, na calculadora «Ligação metálica»,
  com detalhe, memorial e ajuste (D-4063)
- [x] AS.4t [validação] O canto calculado nas «Ligações do projeto», levado ao 3D (chapa de topo e chapa de nó de uma vez), e sem o aviso ACO-08 e a linha «LIGAÇÃO SEM
  VERIFICAÇÃO» onde o cálculo é aceito (D-4064). Pronto com ok visual; a comparação com o CYPE Connect segue na D-4063
- [x] AS.4n Banzo da tesoura partido nos nós («Arco», cumeeira de duas águas e inferior paralelo): flamba de lado até o nó contraventado, como uma
  barra só (D-3737)
- [x] AS.4p Vento na cobertura em arco: o arco lido das terças, coeficientes da NBR 6123:2023 (Tabelas 15 a 17) nas seis partes do arco e nos quatro
  quartos do comprimento, sucção das pontas nas terças, avisos, quadro da aba Vento e do relatório (D-3980, D-3981)
- [ ] AS.4v Treliça de banzo curvo, o que ficou: canto em I com o banzo inferior sobre o pilar; recorte das mesas que não cabe entre as do apoio;
  viga soldada em montante que acaba no eixo do banzo; chapa típica no banzo curvo; consoles por testeira treliçada (D-3731)
- [x] MET.21m Duas águas pela figura da Tabela 7 da NBR 6123:2023: limite de 2h na faixa de barlavento, h até a ponta do beiral e o cpe médio de cada zona
  (D-3078, D-3982, D-3983)
- [x] MET.21n Uma água e paredes pelas figuras das Tabelas 6 e 8 da NBR 6123:2023: zonas do cpe médio, h até a ponta do beiral e limite de 2h nas paredes
  (D-3078, D-3111)
- [ ] MET.21o Vento na parede do oitão acima do beiral (D-3111)
- [x] AS.9i9 Barra metálica solta apoiada em viga de concreto na flecha e na fissuração da viga (D-4360)
- [x] AS.9l4 Cantoneira que trabalha como viga: com carga no vão fica «não verificada», em vez de sair com aproveitamento zero (D-4125)
- [x] AS.9y Terça com calha e guarda-corpo ou escada marinheiro juntos: as torções somadas, também com as das peças do contorno do vão (D-4131)
- [x] AS.9z Plano de trabalho pela face de uma peça ou por pontos no 3D, aberto em 2D, com os pontos presos no plano (D-4132)
- [x] AS.9z2 Fechamento por retângulo ou poligonal fechada no plano de trabalho, com afastamento do pilar (D-4133)
- [x] AS.9z3 Abertura num comando só, por retângulo ou poligonal fechada, em parede, cobertura, laje de painéis e piso metálico (D-4134)
- [x] AS.9z4 Calha, rufo e cumeeira criados à mão, escolhendo uma ou duas águas da telha (D-4135)
- [ ] AS.9z5 Rufo lateral e arremates no encontro com alvenaria ou platibanda: contrarrufo, chapim e pé da parede
- [ ] AS.9z6 Telhamento e vãos, o que ficou: flecha da viga mista com quem sobe na escada marinheiro; nota na ombreira sem costura; carga na ponta do
  balanço; terça com transpasse que apoia guarda-corpo ou escada (D-4131); cisalhamento longitudinal do steel deck, que espera o catálogo com m e k

**L. Cargas sobre a estrutura (pedido do Eng. Rodrigo, 26/12/2026: «carga em nó, barras e planos, igual ao CYPE 3D»)**

- [x] MET.35 Grupo «Cargas na estrutura»: carga em nó, em barra (uniforme, em faixa, triangular, trapezoidal, concentrada e momento, em qualquer
  direção) e em plano, repartida pelas peças; desenho e edição no 3D, filtro por caso com caixas de marcar, peso próprio dos perfis à vista e tabela com a soma (D-3590 a D-3592). Pronto com ok visual
- [x] MET.35c [validação] Barras do plano que não recebem a carga: escolha por clique ou janela na carga em plano, tracejadas no 3D (D-4310)
- [x] MET.35d [validação] Flambagem por barra: KLx, KLy, KLz e Lb da mesa de cima e da de baixo, no automático ou digitados (D-4311)
- [x] MET.43 [validação] Rigidez calculada da ligação no pórtico: aviso quando a classe não é a do modelo, botão «Levar a rigidez ao pórtico» e ponta semirrígida na barra
  metálica (D-4490)
- [x] MET.43b [validação] Repetir esforços e ligações até a rigidez estabilizar, num comando só, com limite de repetições e aviso quando não estabiliza (D-4491)
- [x] MET.43c [validação] Rigidez calculada da placa de base no pé do pilar do pórtico, com aviso, botão e repetição até estabilizar (D-4492)
- [x] MET.43d [validação] Rigidez calculada da emenda de viga no pórtico: uma mola só, na ponta de uma das duas peças (D-4493)
- [x] MET.43e [validação] Rigidez calculada da cumeeira no pórtico, com uma mola só e o vão das duas águas (D-4494)
- [ ] MET.43f Vão da ponta de viga na classe da ligação: de apoio a apoio, como na emenda, sem parar na viga secundária nem na emenda (D-4493)
- [ ] MET.43g Rigidez da ligação, o que ficou: viga agrupada; rigidez de lado; grelha com o fator refeito quando o perfil muda; várias ligações
  calculadas ao mesmo tempo
- [ ] MET.35b Temperatura na barra, carga por m² variável no plano, deslocamento imposto no nó e ida das cargas ao TQS
- [x] MET.44 [validação] Tesoura por dois pontos quaisquer no 3D: marcar os apoios, com prévia, e configurar na janela da macro (D-4620)
- [x] MET.44b [validação] Treliça por croqui no plano dela: barras livres por layer de função, modelos de partida, divisão em espaços iguais, altura e inclinação que levam os
  montantes e as diagonais, pontos de controle que se arrastam, cadeado por barra, atenção fora do nó, apoios de referência, medição e cotas (D-4621 e D-4622)
- [x] MET.44c [validação] O mesmo croqui nos pilares treliçados, de pé, com as quatro faces a partir da face da largura e o pilar inteiro verificado com painéis desiguais (D-4623)
