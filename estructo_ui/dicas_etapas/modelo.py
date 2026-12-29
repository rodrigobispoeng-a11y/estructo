"""Dicas dos botões: Modelo › Modelo, Modelo › Pilares, Modelo › Vigas, Modelo › Lajes, Modelo › Fundações, Modelo › Desenho (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

from estructo_ui.dicas_etapas.comum import CTRL_Z

DICAS = {
    # --- Modelo › Modelo ------------------------------------------------------------------------------------------
    "metalica.vista_trabalho": "Abre um plano do edifício (pavimento, eixo, alinhamento, por 2 ou 3 pontos) para lançar nele "
                               "pilares, vigas e barras de aço em qualquer inclinação. " + CTRL_Z,
    "metalica.nos_e_barras": "Lança a estrutura de aço em 3D, de nó a nó, com o vínculo externo e as cargas de cada nó. Copia pórticos já ligados. "
                             + CTRL_Z,
    "metalica.tirante": "Lança a barra redonda ou o cabo de aço, ponto a ponto, para tirante, contraventamento ou corrente. O tirante só trabalha "
                        "esticado e afrouxa quando seria comprimido. " + CTRL_Z,
    "metalica.carga_no": "Força e momento nos nós da estrutura de aço, em 3D: digite o valor e clique nos nós. " + CTRL_Z,
    "metalica.carga_barra": "Carga nas barras, vigas e pilares: uniforme, em faixa, triangular, trapezoidal, concentrada ou momento, em qualquer "
                            "direção. Digite o valor e clique nas peças. " + CTRL_Z,
    "metalica.carga_plano": "Carga por m² num plano qualquer, marcado pelos cantos. O programa reparte pelas peças do plano, de uma à outra. " + CTRL_Z,
    "metalica.editar_carga": "Clique numa carga da estrutura de aço para mudar ou apagar. " + CTRL_Z,
    "metalica.tabela_cargas": "Lista as cargas dos nós, das barras e dos planos, com a soma por caso.",
    "metalica.tesoura": "Cria a tesoura inteira pelos dois apoios: telhado, treliçado, painéis, perfis e repetição nos outros pórticos. " + CTRL_Z,
    "metalica.tercas": "Lança as terças sobre os banzos ou as vigas de cobertura escolhidos, em todos os pórticos paralelos, com a carga do telhado. "
                       + CTRL_Z,
    "metalica.contraventamento_cobertura": "Contraventa a cobertura entre os pórticos, nos vãos escolhidos. " + CTRL_Z,
    "metalica.contraventamento": "Contraventa um painel entre pilares, pelos dois cantos: X, diagonal ou V invertido. " + CTRL_Z,
    "metalica.pilar_trelicado": "Cria o pilar treliçado pela base e pelo topo, com 2 ou 4 banzos. " + CTRL_Z,
    "metalica.ligacoes": "Liga peças de aço com chapas, parafusos e soldas: clique na primeira peça, na segunda e aperte Enter. Depois a chapa se puxa e "
                         "as cotas se digitam no próprio desenho. " + CTRL_Z,
    "metalica.ligacoes_categoria": "Abre a biblioteca de ligações e escadas: escolha a figura e clique nos perfis, ou nos pontos da escada, na ordem que a linha de comando pede. O último "
                                   "clique cria a ligação. " + CTRL_Z,
    "metalica.ligacoes_projeto": "Lista os nós da estrutura e as ligações dimensionadas. Sugere os grupos de mesmos perfis e esforços parecidos, "
                                 "para um detalhe só.",
    "metalica.importar_ligacoes": "Leva ao 3D da estrutura as ligações dimensionadas que atendem, com as chapas, os furos e as soldas calculados, e as cantoneiras dos vãos da cobertura. " + CTRL_Z,
    "metalica.biblioteca_ligacoes": "Os detalhes de ligação do escritório, por tipo e perfis. A ligação criada entre os mesmos perfis já nasce com o guardado.",
    "metalica.soldar": "Une as peças de aço selecionadas num conjunto de fábrica, numa peça composta ou com solda de obra. " + CTRL_Z,
    "metalica.separar": "Desfaz as soldas das peças selecionadas. As peças ficam no lugar. " + CTRL_Z,
    "metalica.selecionar_conjunto": "Marca em vermelho todas as peças soldadas na fábrica à peça escolhida, com os parafusos delas. Na tesoura e no "
                                    "pilar treliçado, a treliça inteira.",
    "metalica.isolar_conjunto": "Deixa só o conjunto da peça escolhida à vista, com os eixos, na planta, no 3D e nas vistas de trabalho.",
    "metalica.ocultar_conjunto": "Oculta o conjunto da peça escolhida em todas as vistas do modelador. As pranchas saem completas.",
    "metalica.reexibir_pecas": "Traz de volta as peças ocultas ou isoladas.",
    "metalica.vistas_desenho": "Cria vistas 3D, elevações, cortes e detalhes de ligação para a folha, de um grupo, eixo, região ou seleção.",
    "metalica.detalhar_selecao": "Abre o «Gerar detalhamento» com os desenhos das peças escolhidas já marcados.",
    "modelo.grupos": "Reúne elementos num grupo com nome, para ocultar, bloquear, isolar e reexibir de uma vez.",
    "metalica.numerar": "Guarda as marcas das peças de aço, mostra as que mudaram depois de numeradas e compara duas peças.",
    "metalica.listas": "Busca peças de aço por propriedade, mostra o peso e o centro de gravidade delas, define lote e fase e grava a lista de "
                       "material em planilha.",
    "metalica.pecas_conjuntos": "Lista o que sai da fábrica: conjuntos soldados, peças individuais, parafusos e soldas, com marcas e pesos.",
    "metalica.conferir_modelo": "Procura choques entre perfis, chapas e parafusos, peças repetidas ou sem ligação e parafusos que não se montam, e "
                                "mostra cada caso no 3D.",
    "metalica.exportar_cnc": "Grava os arquivos das máquinas da fábrica, uma peça por arquivo: NC no padrão DSTV dos perfis e das chapas e DXF das "
                             "chapas para o corte. Grava também a lista de peças para o programa de produção (.xsr).",
    "metalica.correntes": "Lança as linhas de corrente entre as terças, com as inclinadas e a escora junto à cumeeira. " + CTRL_Z,
    "metalica.abertura": "Abre a parede fechada para uma porta, portão ou janela: corta as longarinas, põe verga, peitoril e ombreiras e leva a elas o "
                         "vento da folha. " + CTRL_Z,
    "metalica.abertura_cobertura": "Abre a cobertura para um domo, uma claraboia, um alçapão ou um exaustor: corta as terças, põe travessas e barrotes e recorta a "
                                   "telha, com a gola em volta. " + CTRL_Z,
    "metalica.fechamento": "Fecha a parede entre pilares: longarinas, montantes, correntes e o oitão até a cobertura. O vento da parede passa a "
                           "agir nas longarinas. " + CTRL_Z,
    "metalica.telhas": "Cobre as terças com telha de aço ou termoacústica: chapas cortadas, emendas sobre as terças, peso e quantidade. " + CTRL_Z,
    "metalica.telhas_parede": "Reveste a parede do fechamento com telha, painel Wall, placa cimentícia, Glasroc ou painel isotérmico, com os recortes das "
                              "portas e janelas. " + CTRL_Z,
    "metalica.steel_deck": "Lança steel deck, painel Wall ou outra chapa numa área marcada por dois cantos, de apoio a apoio. " + CTRL_Z,
    "metalica.abertura_piso": "Abre a laje de steel deck ou o painel de piso para um shaft, uma escada ou um alçapão: recorta as chapas e, pela largura do vão, "
                              "arma a laje em volta ou põe o requadro de aço. " + CTRL_Z,
    "metalica.laje_mista": "Verifica a fôrma na concretagem e a laje mista em serviço, mostra as vigas mistas e guarda os dados do catálogo do fabricante.",
    "metalica.lista_chapas": "Quantidade, medidas e massa das telhas e dos painéis do edifício, com exportação em CSV.",
    "metalica.escada": "Escada reta com longarinas, degraus, patamares e as ligações do pé e do topo. " + CTRL_Z,
    "metalica.escada_lu": "Escada de dois ou três lances, em L ou em U, com os patamares em pilaretes ou presos no edifício e todas as ligações. " + CTRL_Z,
    "metalica.escada_central": "Escada reta num tubo só, no meio, com os degraus em balanço para os dois lados e todas as ligações. " + CTRL_Z,
    "metalica.escada_marinheiro": "Escada vertical com gaiola, presa na parede, nas vigas e longarinas ou num pilar. " + CTRL_Z,
    "metalica.escada_helicoidal": "Escada em caracol com poste central, degraus em leque, chegada e guarda-corpo. " + CTRL_Z,
    "metalica.guarda_corpo": "Corrimão, montantes, travessas e rodapé em volta de um piso metálico, sobre vigas ou longarinas de escada. " + CTRL_Z,
    "metalica.piso": "Piso de grade ou de chapa xadrez sobre as vigas, dividido em peças, com aberturas, fixação e peso. " + CTRL_Z,
    "metalica.maos_francesas": "Trava o banzo inferior, ou a mesa de baixo da viga de cobertura, nas terças. " + CTRL_Z,
    "metalica.posicao": "Põe o perfil ao lado, acima ou abaixo da linha lançada, gira, desloca, avança as pontas e encosta noutra peça. " + CTRL_Z,
    "metalica.curvar": "Curva a barra pela flecha ou pelo raio, com as pontas no lugar, e endireita de volta. " + CTRL_Z,
    "metalica.agrupar": "As peças de aço selecionadas passam a dividir perfil, extremos e giro: mudar uma muda todas. Valem as propriedades da "
                        "peça de perfil mais pesado. " + CTRL_Z,
    "metalica.desagrupar": "As peças selecionadas saem do grupo e ficam com as propriedades que têm. " + CTRL_Z,
    "premoldado.etapas": "Divide o edifício pré-moldado em regiões e diz, em cada etapa, até que piso cada uma está montada e solidarizada. O 3D mostra "
                         "a montagem etapa por etapa.",
    "modelo.pavimento_atual": "Abre a lista de pavimentos para escolher em qual planta trabalhar.",
    "modelo.pavimento_acima": "Passa a planta de trabalho para o pavimento de cima.",
    "modelo.pavimento_abaixo": "Passa a planta de trabalho para o pavimento de baixo.",
    "modelo.regerar": "Redesenha todas as plantas abertas e remonta as vistas 3D a partir do modelo.",
    "modelagem.referencia": "Coloca um DXF (arquitetura) como fundo da planta atual, na origem do modelo. Fica "
                            "ligado ao arquivo.",
    "modelo.referencias_visiveis": "Liga ou desliga as referências externas em todas as plantas abertas.",
    "modelagem.copiar_planta": "Copia elementos da planta atual para outra planta (padrão: a de cima), nas mesmas "
                               "coordenadas, escolhendo o que copiar. " + CTRL_Z,
    "modelo.transformacao_global": "Origem compartilhada do projeto, para o IFC e o DXF caírem na origem da "
                                   "arquitetura. «Ponto conhecido…» pede um clique na planta e as coordenadas dele.",
    "modelagem.numeracao": "Renumera os elementos da planta (pilares, vigas, lajes) pelo critério escolhido no "
                           "menu.",
    "modelagem.padrao_titulos": "Padrão dos títulos dos elementos na planta (texto, tamanho, posição) por tipo de "
                                "elemento.",
    "modelo.capturas": "Liga e desliga os modos de captura (extremidade, meio, interseção, perpendicular...) usados "
                       "nos cliques da planta.",
    "modelo.layers": "Abre a caixa de layers: oculta, isola, congela ou bloqueia por tipo de elemento.",
    "modelo.parametros_visualizacao": "O que a planta mostra e como: títulos, dimensões, hachuras, cargas, cores.",
    "modelagem.consistencia": "Refaz a lista de ocorrências da planta: erros que impedem o processamento e "
                              "observações para conferir.",
    "modelo.processar_pavimento": "Processa só o pavimento atual (grelha). Só roda sem erros de consistência.",
    "modelagem.verificar": "Conferência rápida da planta atual numa janela só: consistência, interferências e "
                           "conectividade.",
    "modelagem.marcadores": "Mostra ou esconde, na planta e no 3D, os marcadores das ocorrências da Central de "
                            "avisos.",
    "modelagem.central": "Refaz e mostra a Central de avisos do edifício: consistência, escadas, enchimentos e os "
                         "avisos do último dimensionamento.",
    "modelagem.conectividade": 'Lista os elementos da planta atual com problema de ligação (soltos ou sem apoio); eles ficam selecionados.',
    "modelo.visualizacao_3d": "Abre a vista 3D do modelo.",
    "modelagem.eixos": "Cria eixos de locação em malha, pelos espaçamentos em X e Y. Um Ctrl+Z desfaz a malha toda.",
    "modelagem.editar_eixos": "Nome e pontas de todos os eixos numa tabela. Um Ctrl+Z desfaz tudo.",
    # --- Modelo › Pilares -----------------------------------------------------------------------------------------
    "pilares.inclinado": "A janela pede os pavimentos inicial e final e a seção; Aplicar segue para os cliques do "
                         "pé e do topo na planta.",
    "pilares.inserir_em_eixos": "Lança um pilar em cada cruzamento de eixos escolhido, com a seção e o ponto de "
                                "inserção atuais.",
    "pilares.dados": "Dados de partida dos próximos pilares lançados: seção, ponto de inserção, ângulo, nasce e "
                     "morre.",
    "pilares.secoes_por_planta": "Seção do pilar escolhido em cada pavimento, numa tabela, para variar a seção ao "
                                 "longo da prumada.",
    "pilares.vinculos": "Vínculos e molas dos pilares escolhidos no pórtico e na grelha (engaste, articulação, "
                        "rigidez de mola).",
    "pilares.rotacionar": "Gira os pilares escolhidos em 90° em torno do ponto de inserção (como o F4 no "
                          "lançamento).",
    "pilares.ponto_insercao": "Troca o ponto de inserção dos pilares escolhidos (centro, cantos, meio das faces), "
                              "como o F2 no lançamento.",
    "pilares.renumerar": "Renumera os pilares do edifício pelo critério de numeração.",
    "pilares.interferencias": 'Lista pilar sobre pilar e pilar dentro de abertura, por planta; os envolvidos ficam selecionados.',
    # --- Modelo › Vigas -------------------------------------------------------------------------------------------
    "vigas.consolo": "Lança um consolo com um clique na face do pilar ou da viga. A janela pede a família e o nível; o consolo "
                     "acompanha o pilar ou a viga.",
    "vigas.familias_consolo": "Medidas das famílias de consolos do edifício. Mudar uma família muda todos os consolos dela.",
    "vigas.inserir_face_inferior": "Lança a viga com a linha de clique na face de baixo da seção (na planta).",
    "vigas.inserir_face_superior": "Lança a viga com a linha de clique na face de cima da seção (na planta).",
    "vigas.dados": "Dados de partida das próximas vigas lançadas: seção, alinhamento, desnível e material.",
    "vigas.unir": "Une duas vigas que se encontram pela ponta numa só; a de maior número sai. Ctrl+Z separa de "
                  "novo.",
    "vigas.retificar": "Alinha as vigas escolhidas com os eixos mais próximos, dentro da tolerância dos critérios.",
    "vigas.inverter": "Inverte o sentido das vigas escolhidas: título e dimensão giram 180°. " + CTRL_Z,
    "vigas.mover_face": 'Clique perto da face da viga que vai andar e depois o ponto por onde ela passa; a outra face fica. Num vão com largura ou excentricidade própria, muda só ele.',
    "vigas.articular": 'Clique perto da ponta da viga: ela alterna entre articulada e engastada na viga de apoio.',
    "vigas.articular_trecho": 'Na janela, o fator de restrição da ponta do trecho à flexão, à flexão lateral, à torção e '
                              'à força normal (0 articulado, 1 engastado); clique perto do apoio, do lado do trecho. '
                              'Tudo vale no pórtico; na grelha só a flexão. Clicar numa articulação a retira.',
    "vigas.ligacao_9062": 'Clique perto da ponta da viga pré-moldada: a calculadora da NBR 9062 abre com os dados dela e grava o fator '
                          'de engaste f calculado.',
    "vigas.ligacao_pilar": 'Clique perto da ponta da viga e depois no pilar: a ponta vai até o pilar na direção do trecho.',
    "vigas.cruzamentos": "Em cada encontro de vigas sem pilar, diga qual viga apoia em qual.",
    # --- Modelo › Lajes -------------------------------------------------------------------------------------------
    "lajes.furo_capa": "Desenha um furo só na capa da laje (nervurada ou treliçada), sem cortar as nervuras.",
    "lajes.bordo": "Fecha o contorno da laje onde não há viga, por cliques como a viga. Enter conclui, U desfaz o "
                   "vértice, Esc sai.",
    "lajes.escada": "A janela pede o tipo e os níveis onde a escada nasce e morre; Aplicar segue para os cliques "
                    "na planta.",
    "lajes.rampa": "Laje inclinada de lados livres: a janela pede os níveis do pé e do topo, a espessura e as cargas; os "
                   "cliques marcam o pé e o topo, que se ligam ao patamar ou à viga do nível deles.",
    "lajes.dados": "Dados de partida das próximas lajes lançadas: tipo, espessura, desnível e cargas.",
    "lajes.carregamentos": "Cargas por área da laje escolhida (ou lineares da viga escolhida). " + CTRL_Z,
    "lajes.vinculacoes": "Mostra e troca a vinculação das bordas das lajes (apoiada, engastada, livre).",
    "lajes.enchimentos": "Catálogo de enchimentos (EPS, cubetas, blocos) para as lajes nervuradas e treliçadas.",
    "lajes.alveolar": "Escolha o painel do fabricante, a capa e a direção; depois clique as lajes e Enter. Os painéis apoiam na "
                      "viga até o eixo dela ou passam direto, e saem recortados nos pilares e nas aberturas.",
    "lajes.pi": "Escolha a seção π (duplo T), a capa e a direção; depois clique as lajes e Enter. Os painéis saem em concreto armado, "
                "com as barras, os estribos e as telas calculados.",
    "lajes.painel_no_elemento": "A janela pede a folga; depois clique o pilar, a viga, o muro ou o volume: os painéis em volta "
                                "passam a contorná-lo. O recorte acompanha o elemento quando ele anda. " + CTRL_Z,
    "lajes.recortar_painel": "Clique os vértices do recorte sobre os painéis e Enter; dois cantos opostos fazem um "
                             "retângulo. " + CTRL_Z,
    "lajes.ajustar_ponta": "Clique no painel, perto da ponta que vai mudar, e depois até onde ela vai: encurta ou estica "
                           "sobre a viga. " + CTRL_Z,
    "lajes.retirar_ajustes": "Tira os recortes e as pontas ajustadas das lajes escolhidas: os painéis voltam à distribuição "
                             "automática. " + CTRL_Z,
    "lajes.catalogo_vigotas": "Catálogo de treliças e de vigotas metálicas: medidas, peso e as que o dimensionamento "
                              "usa.",
    "lajes.distribuir_nervuras": "Clique a laje: os enchimentos são distribuídos pela direção e pelo catálogo "
                                 "escolhidos.",
    "lajes.inserir_cubeta": "Clique o ponto: insere uma cubeta do catálogo na laje nervurada.",
    "lajes.vigotas_justapostas": "Clique a faixa da laje treliçada onde as vigotas ficam encostadas (sob "
                                 "alvenaria).",
    "lajes.apagar_enchimentos": "Apaga todos os enchimentos da laje escolhida. " + CTRL_Z,
    "lajes.capiteis": 'Clique dois cantos opostos do capitel dentro da laje nervurada; os enchimentos debaixo dele saem.',
    "lajes.capitel_poligonal": 'Clique os vértices do capitel em L, T, U ou cruz (lados paralelos às nervuras) e '
                               'Enter; os enchimentos debaixo dele saem.',
    "lajes.nervuras": 'Clique o início e o fim da nervura dentro da laje nervurada; os enchimentos que a linha atravessa saem.',
    "lajes.copiar_nervuras": 'Clique a laje de origem e depois a de destino: o destino fica com a fôrma, a capa e o ângulo da origem.',
    "lajes.radier": 'Clique dois cantos opostos do radier na planta de fundação; a espessura vem dos critérios de modelagem.',
    "lajes.estaca_radier": "Clique dentro do radier onde vai a estaca; os dados são os da última estaca dele.",
    "lajes.estacas_radier": "Tabela das estacas do radier: posição, diâmetro, comprimento, molas e carga admissível; distribui em malha.",
    # --- Modelo › Fundações ---------------------------------------------------------------------------------------
    "fundacoes.estacas": 'Clique dentro do bloco onde vai a estaca; o diâmetro é o das estacas dele.',
    "fundacoes.estaca_broca": "Clique sobre a viga baldrame onde vai a broca; o diâmetro e a profundidade (do fundo da "
                              "viga à ponta) vêm da janela. A broca nasce na planta de baixo e é detalhada como estaca "
                              "na prancha de fundações.",
    "fundacoes.vigas_rigidez": "Escolha a sapata reta e abra: a tabela pede direção, posição e seção das vigas que a enrijecem; «Nos pilares» põe uma em cada "
                               "eixo de pilar. Elas trabalham na interação solo-estrutura, com a sapata flexível.",
    "fundacoes.dados": 'Abre a janela do lançamento da fundação escolhida (bloco, sapata ou viga alavanca), preenchida, para editar.',
    "fundacoes.cota": "Fixa a cota de topo ou de base das fundações escolhidas; as demais medidas se ajustam.",
    "fundacoes.alterar": 'Abre a janela do lançamento da fundação escolhida (bloco, sapata ou viga alavanca), preenchida, para alterar.',
    "fundacoes.importar": "Traz fundações de outros programas (por ora o SapataCalc). A sapata vai para a planta "
                          "onde nascem os pilares de mesmo nome.",
    "modelagem.interferencias": "Lista as interferências das instalações (furos, shafts, tubulações) com vigas, "
                                "pilares e lajes.",
    # --- Modelo › Desenho -----------------------------------------------------------------------------------------
    "desenho.malha_eixos": "Cria eixos de locação em malha, pelos espaçamentos em X e Y. Um Ctrl+Z desfaz a malha "
                           "toda.",
    "desenho.eixos_pilares": "Cria a malha de eixos sobre os pilares existentes, com a cotagem entre eixos e "
                             "acumulada. Um Ctrl+Z desfaz tudo.",
    "desenho.titulo_automatico": "Põe o título de fôrma no canto superior esquerdo de todas as plantas, na mesma "
                                 "posição, com o nome de cada pavimento. Apagar numa planta não mexe nas outras.",
    "desenho.cotar_automaticamente": "Cota a planta de fôrmas: faces dos pilares, eixos, acumulada, total e "
                                     "aberturas. Repetir atualiza sem desfazer o que você editou ou apagou. " + CTRL_Z,
}
