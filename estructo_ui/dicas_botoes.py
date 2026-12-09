"""Explicação própria de cada comando do ribbon (pedido do Eng. Rodrigo, 27/11/2026: «aprimore os ícones, botões,
ícones de ajuda, explicações»; lote 2 da D-640). Completa `dicas_comandos.DICAS`, que tem a vez quando os dois
explicam o mesmo comando. Uma ou duas frases: o que o comando faz e o que o usuário faz em seguida."""
from __future__ import annotations

CTRL_Z = "Ctrl+Z desfaz."
SEM_PROJETO = "Precisa de um projeto aberto."

DICAS_BOTOES = {
    # --- Projeto ------------------------------------------------------------------------------------------------------
    "projeto.edificio": "Abre os dados do edifício e a lista de pavimentos. Sem edifício no projeto, cria o primeiro.",
    "projeto.novo_edificio": "Cria um edifício novo no projeto: primeiro escolha o modelo de partida (template), "
                             "depois preencha os dados do edifício.",
    "projeto.unidades": "Unidades de cada grandeza do projeto (força, comprimento, tensão...) e as casas decimais "
                        "mostradas nas telas. O cálculo interno não muda.",
    "projeto.pavimentos": "Abre os dados do edifício na lista de pavimentos: nomes, níveis, pés-direitos, "
                          "repetições e tipos.",
    "projeto.materiais": "Concretos, aços e demais materiais do projeto, com as propriedades usadas no cálculo. "
                         + SEM_PROJETO,
    "projeto.durabilidade": "Classe de agressividade e cobrimentos do edifício (NBR 6118, item 7.4), por tipo de "
                            "elemento.",
    "projeto.incendio": "Requisitos de resistência ao fogo do edifício (NBR 15200): TRRF e as dimensões mínimas "
                        "que o dimensionamento confere.",
    "projeto.funcionalidades": "Liga e desliga as frentes do programa neste projeto (protensão, geotecnia, "
                               "volumetria...). As desligadas somem do ribbon.",
    "projeto.criterios": "Abre a Central de critérios: todas as opções de cálculo e de desenho do projeto, por "
                         "categoria, com o valor padrão ao lado.",
    "projeto.criterios_alterados": "Abre a Central de critérios mostrando só o que foi alterado em relação ao "
                                   "padrão.",
    "projeto.biblioteca_aplicar": "Aplica uma biblioteca do escritório (materiais e critérios) ao projeto, "
                                  "mostrando o antes e o depois. " + CTRL_Z,
    "projeto.biblioteca_salvar": "Grava os materiais e os critérios deste projeto como biblioteca do escritório, "
                                 "para usar em outros projetos.",
    "projeto.tabela_cargas": "Biblioteca de cargas do escritório (revestimentos, paredes, sobrecargas), usada nos "
                             "lançamentos de carga.",
    "programa.camadas": "Tabelas de conversão de camadas (layers) do escritório para DXF.",
    "projeto.esquema_plotagem": "Esquema de plotagem do edifício: cor, espessura e estado de cada elemento nas "
                                "plantas; exporta e importa o esquema.",
    "projeto.config_dwg": "Layers do DWG/DXF do edifício: começam iguais às da fôrma no esquema de plotagem e "
                          "podem ser trocadas.",
    # --- Modelo › Modelo ----------------------------------------------------------------------------------------------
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
    # --- Modelo › Pilares ---------------------------------------------------------------------------------------------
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
    # --- Modelo › Vigas -----------------------------------------------------------------------------------------------
    "vigas.inserir_face_inferior": "Lança a viga com a linha de clique na face de baixo da seção (na planta).",
    "vigas.inserir_face_superior": "Lança a viga com a linha de clique na face de cima da seção (na planta).",
    "vigas.dados": "Dados de partida das próximas vigas lançadas: seção, alinhamento, desnível e material.",
    "vigas.unir": "Une duas vigas que se encontram pela ponta numa só; a de maior número sai. Ctrl+Z separa de "
                  "novo.",
    "vigas.retificar": "Alinha as vigas escolhidas com os eixos mais próximos, dentro da tolerância dos critérios.",
    "vigas.inverter": "Inverte o sentido das vigas escolhidas: título e dimensão giram 180°. " + CTRL_Z,
    "vigas.mover_face": 'Clique perto da face da viga que vai andar e depois o ponto por onde ela passa; a outra face fica.',
    "vigas.articular": 'Clique perto da ponta da viga: ela alterna entre articulada e engastada na viga de apoio.',
    "vigas.ligacao_pilar": 'Clique perto da ponta da viga e depois no pilar: a ponta vai até o pilar na direção do trecho.',
    "vigas.cruzamentos": "Em cada encontro de vigas sem pilar, diga qual viga apoia em qual.",
    # --- Modelo › Lajes -----------------------------------------------------------------------------------------------
    "lajes.furo_capa": "Desenha um furo só na capa da laje (nervurada ou treliçada), sem cortar as nervuras.",
    "lajes.bordo": "Fecha o contorno da laje onde não há viga, por cliques como a viga. Enter conclui, U desfaz o "
                   "vértice, Esc sai.",
    "lajes.escada": "A janela pede o tipo e os níveis onde a escada nasce e morre; Aplicar segue para os cliques "
                    "na planta.",
    "lajes.dados": "Dados de partida das próximas lajes lançadas: tipo, espessura, desnível e cargas.",
    "lajes.carregamentos": "Cargas por área da laje escolhida (ou lineares da viga escolhida). " + CTRL_Z,
    "lajes.vinculacoes": "Mostra e troca a vinculação das bordas das lajes (apoiada, engastada, livre).",
    "lajes.enchimentos": "Catálogo de enchimentos (EPS, cubetas, blocos) para as lajes nervuradas e treliçadas.",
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
    # --- Modelo › Fundações -------------------------------------------------------------------------------------------
    "fundacoes.estacas": 'Clique dentro do bloco onde vai a estaca; o diâmetro é o das estacas dele.',
    "fundacoes.estaca_broca": "Clique sobre a viga baldrame onde vai a broca; o diâmetro e a profundidade (do fundo da "
                              "viga à ponta) vêm da janela. A broca nasce na planta de baixo e é detalhada como estaca "
                              "na prancha de fundações.",
    "fundacoes.dados": 'Abre a janela do lançamento da fundação escolhida (bloco, sapata ou viga alavanca), preenchida, para editar.',
    "fundacoes.cota": "Fixa a cota de topo ou de base das fundações escolhidas; as demais medidas se ajustam.",
    "fundacoes.alterar": 'Abre a janela do lançamento da fundação escolhida (bloco, sapata ou viga alavanca), preenchida, para alterar.',
    "fundacoes.importar": "Traz fundações de outros programas (por ora o SapataCalc). A sapata vai para a planta "
                          "onde nascem os pilares de mesmo nome.",
    "modelagem.interferencias": "Lista as interferências das instalações (furos, shafts, tubulações) com vigas, "
                                "pilares e lajes.",
    # --- Modelo › Desenho ---------------------------------------------------------------------------------------------
    "desenho.malha_eixos": "Cria eixos de locação em malha, pelos espaçamentos em X e Y. Um Ctrl+Z desfaz a malha "
                           "toda.",
    "desenho.eixos_pilares": "Cria a malha de eixos sobre os pilares existentes, com a cotagem entre eixos e "
                             "acumulada. Um Ctrl+Z desfaz tudo.",
    "desenho.titulo_automatico": "Põe o título de fôrma no canto superior esquerdo de todas as plantas, na mesma "
                                 "posição, com o nome de cada pavimento. Apagar numa planta não mexe nas outras.",
    "desenho.cotar_automaticamente": "Cota a planta de fôrmas: faces dos pilares, eixos, acumulada, total e "
                                     "aberturas. Repetir atualiza sem desfazer o que você editou ou apagou. " + CTRL_Z,
    # --- Cargas -------------------------------------------------------------------------------------------------------
    "modelagem.carga_distribuida": "Cargas por área da laje escolhida (ou lineares da viga escolhida). " + CTRL_Z,
    "cargas.ler": "Somatório das cargas do edifício por pavimento e por tipo, para conferência.",
    "cargas.casos": "Casos de carga do edifício (permanentes, variáveis, vento...) com os coeficientes de cada um.",
    # --- Análise ------------------------------------------------------------------------------------------------------
    "analise.processar": "Processa o edifício (F5). Só roda sem erros de consistência; abre antes o plano do que "
                         "será feito.",
    "analise.modelo_analitico": "Mostra o modelo analítico (pórtico e grelhas) numa janela própria, sem o sólido.",
    "analise.visualizador_esforcos": "Esforços e deslocamentos do pórtico espacial e das grelhas em 3D, como o "
                                     "visualizador do TQS: diagramas em cores com legenda, pavimento inicial e final, "
                                     "árvore do edifício e os dados do elemento escolhido.",
    "analise.estabilidade": "Estabilidade global com o vento: γz e α de cada caso, FAVt e γz de cada combinação, "
                            "gráfico polar por ângulo e a explicação de cada número (15.5.2 e 15.5.3).",
    "analise.diagramas": "Diagramas de momento da grelha do pavimento, por combinação.",
    "analise.deformada": "Deformada (flechas) da grelha do pavimento, por combinação.",
    "analise.reacoes": "Reações de apoio da grelha do pavimento, por combinação.",
    "analise.relatorios": "Relatórios do último processamento: validação e aceite por grupo (vigas, pilares, lajes, "
                          "fundações, muros), com aproveitamento e taxas; clique para descer ao elemento e ao lance.",
    "protensao.lajes": "Editor de lajes protendidas do pavimento atual, como o do TQS: lança as RPUs (regiões de "
                       "protensão uniforme) e as RTEs (regiões de transferência de esforços) e verifica a consistência.",
    "analise.diagramas_viga": "M, V, T e flecha da viga escolhida, por combinação, com os apoios alinhados. Processa "
                              "a grelha se ainda não houver.",
    # --- Dimensionamento ----------------------------------------------------------------------------------------------
    "dimensionamento.vigas.processar": "Dimensiona as vigas pela grelha de cada pavimento (flexão, cisalhamento, "
                                       "flecha). O andamento aparece numa janela; os avisos vão para a Central.",
    "dimensionamento.vigas.resultados": "Tabela de resultados das vigas: armaduras, verificações e avisos, por "
                                        "trecho.",
    "dimensionamento.pilares.processar": "Dimensiona os pilares pelo pórtico, lance a lance. O andamento aparece "
                                         "numa janela; os avisos vão para a Central.",
    "dimensionamento.pilares.resultados": "Tabela de resultados dos pilares: armaduras e verificações por lance.",
    "dimensionamento.fundacoes.processar": "Dimensiona sapatas e blocos sobre estacas pelo pórtico. O andamento "
                                           "aparece numa janela; os avisos vão para a Central.",
    "dimensionamento.fundacoes.resultados": "Resultados das sapatas e dos blocos: dimensões, tensões, armaduras e "
                                            "verificações.",
    # --- Armaduras e documentação -------------------------------------------------------------------------------------
    "detalhamento.armaduras": "Escolha o elemento na planta: o detalhe dele abre no editor de armaduras. Sem "
                              "detalhe, o Detalhar elementos daquele tipo roda antes.",
    "documentacao.criar_folha": "Cria uma folha nova na pasta Desenhos; ela entra na lista de emissão «Em edição».",
    "documentacao.criterios_pranchas": "Critérios de distribuição dos desenhos nas pranchas (formato, margens, "
                                       "ordem).",
    "documentacao.gerar_detalhamento": "Escolha o que vira folha (fôrmas, armaduras de cada tipo) e de quais "
                                       "pavimentos; as folhas novas entram na lista de emissão.",
    "documentacao.nomenclatura_folhas": "Nome padrão das folhas e formato preferido para cada conteúdo.",
    "documentacao.estilo_perspectivas": "Cores, sombra, texturas e posição do sol das perspectivas 3D da folha.",
    "documentacao.anotacoes": "Anotações e compatibilização do edifício: comentários, pendências e respostas.",
    "documentacao.exportar": "Emite as folhas escolhidas em DXF e PDF, com revisão e carimbo.",
    "documentacao.planta_dxf": "Grava a planta do pavimento de trabalho em DXF como sai nas fôrmas, com as layers "
                               "da configuração do DWG.",
    "documentacao.lista_emissao": "Lista de emissão do edifício: folhas, revisões e situação de cada uma.",
    "documentacao.memorial": "Memorial de cálculo do edifício selecionado, em PDF.",
    # --- BIM e geotecnia ----------------------------------------------------------------------------------------------
    "bim.compatibilizacao": "Anotações de compatibilização com as outras disciplinas.",
    "bim.importar_ifc": "Abre o 3D da compatibilização e carrega o IFC de outra disciplina (arquitetura, hidráulica, "
                        "sanitário, elétrica…) na mesma origem da estrutura.",
    "bim.interferencias": "Confere a estrutura contra os IFC das outras disciplinas (tubos, dutos, eletrocalhas, "
                          "paredes) e cria uma anotação de compatibilização para cada interferência nova, com a "
                          "marcação no ponto, na disciplina do IFC.",
    "bim.exportar_ifc": "Grava a estrutura em IFC4 (pilares, vigas, lajes, sapatas, blocos e estacas como sólidos "
                        "cortados na face, um andar por pavimento e a origem compartilhada) para federar com a "
                        "arquitetura e as instalações no Revit, Navisworks, Solibri ou Trimble Connect.",
    "documentacao.gerar_viewer": "Grava um arquivo HTML com o 3D da estrutura e as folhas em PDF da mesma pasta, "
                                 "para o cliente e a obra abrirem no navegador ou no celular, sem o Estructo e sem "
                                 "internet.",
    "bim.exportar_dxf_3d": "Grava o 3D da estrutura (só os elementos estruturais, sem os IFC das outras disciplinas) "
                           "em DXF: cada peça como bloco de faces 3D, uma camada por tipo (pilares, vigas, lajes, "
                           "fundações), em metros, para abrir no AutoCAD, Revit, SketchUp ou Navisworks.",
    "bim.bcf": "Exporta os itens da compatibilização em BCF 2.1 (.bcfzip) ou importa o BCF de outra disciplina, com "
               "comentários, vista e captura.",
    "bim.relatorio_compatibilizacao": "Relatório de compatibilização: as disciplinas em cartões; clique para ver os "
                                      "itens, as vistas capturadas e os comentários. Gera o PDF e abre o 3D com os IFC "
                                      "das disciplinas.",
    "bim.importar_tqs": "Cria uma obra nova com o edifício de uma pasta do TQS: plantas, pilares, vigas, lajes, "
                        "escadas e cargas. A obra aberta não muda (pergunta antes se há alterações não salvas).",
    "bim.enviar_tqs": "Grava numa pasta nova, fora do TQS, o que o Modelador do TQS precisa para montar este edifício: "
                      "DXF de fôrmas por planta, roteiro em cm e tf, pacote JSON e o MONTAR-NO-TQS.bat, que monta e "
                      "processa na V26 com dois cliques.",
    "bim.trazer_tqs": "Volta do TQS sem procurar pastas: acha o edifício que o MONTAR-NO-TQS.bat montou e processou, "
                      "confere a montagem e abre a comparação de resultados já nele.",
    "bim.atualizar_original_tqs": "Traz para este edifício o que foi mudado no TQS depois do «Enviar ao TQS»: seções, "
                                  "posições, espessuras, cargas, elementos novos e apagados. O que também mudou aqui "
                                  "depois do envio fica como está. Um Ctrl+Z desfaz.",
    "bim.conferir_montagem_tqs": "Lê a pasta do edifício montado no TQS e confere, com folga de 1 mm, se as plantas, "
                                 "os pilares, as vigas e as lajes lançadas lá são as deste edifício. Não grava nada.",
    "bim.conferir_tqs": "Compara o peso de aço de cada detalhe importado do TQS com o da armação calculada pelo "
                        "Estructo, por bitola.",
    "bim.levar_tqs_editor": "Leva ao editor de armaduras as posições importadas do TQS que conferem com a tabela de "
                            "ferros do próprio TQS: viram ferros comuns, com origem «importado do TQS», e o Processar "
                            "não refaz o detalhe. As posições que divergem continuam travadas. " + CTRL_Z,
    "bim.promover_tqs": "Relê o DXF dos elementos importados do TQS como desenho (os que vieram sem o DWG nativo) e "
                        "converte em ferros os que conferem com a tabela de ferros do DXF (hoje, as sapatas). Os "
                        "demais seguem como desenho. " + CTRL_Z,
    "bim.conferir_forma_tqs": "Confere cada planta importada com a fôrma do TQS (FOR<nnnn>.DXF da pasta da planta "
                              "ou, sem ele, o FOR<nnnn>.DWG): pilares, vigas, lajes, sapatas e cotas, com o relatório. "
                              "Dois cliques numa diferença levam até ela. Não grava nada.",
    "bim.comparar_tqs": "Compara os resultados do TQS (listagens da pasta do edifício) com os do Estructo: vigas "
                        "por vão e pilares por lance, com as tolerâncias e as hipóteses dos dois programas.",
    "volumetria.selecionar_grupo": "Seleciona todos os objetos do grupo de volumetria do objeto escolhido.",
    "volumetria.desagrupar": "Desfaz o grupo de volumetria escolhido; os objetos ficam soltos. " + CTRL_Z,
    "piscinas.parede": "Lança a parede de concreto da piscina como uma viga: cada clique é um vértice da linha média. "
                       "Enter ou botão direito concluem, U desfaz o ponto. Espessura, altura e desnível no painel.",
    "piscinas.criar": "Junta numa piscina as paredes, as lajes de fundo, as escadas e os enchimentos selecionados "
                      "(o conjunto que se calcula junto: água, empuxo do solo e base sobre solo elástico).",
    "piscinas.corte": "Traça um corte da piscina na posição desejada em planta: dois cliques dão a linha (paralela a x "
                      "ou a y). O detalhe da piscina sai com os cortes traçados, no lugar dos A-A e B-B automáticos.",
    "piscinas.calcular": "Calcula a piscina selecionada (ou a única do pavimento): água e empuxo com ela vazia e "
                         "cheia, tensões no solo na base sobre laje elástica, flutuação e armaduras.",
    "geotecnia.muro_arrimo": "Lança o muro como uma viga: cada clique é um vértice da linha de lançamento. Enter "
                             "conclui, U desfaz o vértice, Esc sai.",
    # --- Ferramentas --------------------------------------------------------------------------------------------------
    "janela.paineis": "Mostra ou esconde os painéis da janela (árvore, itens da pasta, propriedades, tabelas).",
    "ver.tema": "Troca entre o tema claro e o escuro na hora, com as janelas abertas. A escolha fica para as próximas aberturas.",
    "janela.restaurar_layout": "Volta os painéis e as janelas para a arrumação de fábrica.",
    "ver.minimizar_ribbon": "Deixa o ribbon só com a linha de abas (Ctrl+F1 ou duplo clique numa aba alterna).",
    "ver.area_maxima": 'Esconde os painéis e recolhe o ribbon (F11); de novo, volta como estava.',
    "ferramentas.compactar": 'Gera uma cópia única do projeto salvo para enviar ou arquivar (backup, conferência ou completo). Salve antes.',
    "ferramentas.restaurar": 'Abre um modelo compactado e devolve os resultados guardados nele à pasta ao lado.',
    "ferramentas.versoes": 'Lista as versões que o salvamento automático guardou ao lado do projeto (pasta Obra_versoes), com data e hora: abrir uma como cópia ou restaurar sobre o projeto (a atual vira versão antes).',
    "ferramentas.limpar_edificio": 'Apaga do edifício os resultados do processamento, os desenhos de armação e, se marcadas, as folhas emitidas. A janela mostra quanto há de cada e confirma.',
    "ferramentas.estilos_planta": "Estilos da planta: cores, espessuras e textos de cada elemento na tela.",
    "ferramentas.blocos": "Biblioteca de blocos de detalhes (símbolos e desenhos padrão) do escritório.",
    "calculadora.viga": "Calculadora de seção de viga: flexão, cisalhamento e fissuração, fora do modelo.",
    "calculadora.viga_protendida": "Calculadora de viga protendida (monocordoalha engraxada): com a viga protendida "
                                   "escolhida na planta, puxa geometria e esforços do modelo; sem ela, viga avulsa "
                                   "biapoiada. Cabos, tensões, ELU, cortante e detalhe da passiva.",
    "calculadora.laje_protendida": "Calculadora de laje protendida numa faixa de 1 m (cordoalhas por metro): tensões, "
                                   "número de cordoalhas, passiva e cortante sem estribos, fora do modelo.",
    "calculadora.pilar": "Calculadora de pilar isolado: esforços, efeitos de 2ª ordem e armação, fora do modelo.",
    "calculadora.secao_obliqua": "Seção qualquer em flexão oblíqua: superfície e curvas de interação.",
    "calculadora.sapata": "Calculadora de sapata isolada (motor do SapataCalc), fora do modelo.",
    "calculadora.alavanca": "Calculadora de viga alavanca com a sapata de divisa, fora do modelo.",
    "calculadora.bloco": "Calculadora de bloco sobre estacas, fora do modelo.",
    "calculadora.muro": "Calculadora de muro de arrimo em L (motor do MuroCalc): estabilidade e armação, fora do modelo.",
    "calculadora.puncao": "Calculadora de punção em laje lisa (motor do PunçãoCalc), fora do modelo.",
    "calculadora.estaca": "Calculadora de estaca isolada pela sondagem SPT (motor do FundaCalc), fora do modelo.",
    "calculadora.laje": "Calculadora de laje maciça retangular sobre vigas (grelha e armadura das lajes), fora do modelo.",
    "calculadora.chumbamento": "Calculadora de chumbamento químico de barras da viga em concreto existente (ancoragem "
                               "por aderência da NBR 6118, procedimento França 9406), fora do modelo.",
    "calculadora.escada": "Calculadora de escada lisa (lance biapoiado armado como laje), fora do modelo.",
    # --- Ver ----------------------------------------------------------------------------------------------------------
    "ver.vista3d_janela": "Abre a vista 3D numa janela separada, para outro monitor.",
    "ver.vista3d": "Mostra a vista 3D do modelo ao lado da planta.",
    "ver.cortes": 'Menu dos cortes da planta: cria um corte novo ou mostra um corte existente no 3D.',
    "ver.isolar": 'Menu para isolar a seleção, ocultar a seleção ou mostrar tudo de novo.',
    "ver.visibilidade": "O que cada vista mostra: tipos de elemento, camadas e filtros.",
    "ver.parametros": "Modelos de vista: conjuntos prontos de visibilidade e estilo para aplicar às vistas.",
    "ver.chamada": 'Clique a ponta da chamada (no trecho detalhado) e depois o centro da marca; o número segue o último.',
    "ver.estilos_plotagem": "Cor e espessura de impressão de cada elemento na vista.",
    "ver.distancia": "Clique dois pontos: mostra a distância, os deltas e o ângulo.",
    "ver.area": "Clique o contorno: mostra a área e o centro de gravidade.",
    "ver.inercia": 'Clique os vértices do contorno e Enter (dois cantos e Enter: retângulo); área, CG e inércias aparecem numa janela.',
    # --- Abas contextuais ---------------------------------------------------------------------------------------------
    "edificio.editar": "Abre os dados do edifício escolhido.",
    "pavimento.editar": "Abre a lista de pavimentos do edifício (níveis, pés-direitos, repetições).",
    "pavimento.tornar_atual": "Torna o pavimento escolhido a planta de trabalho.",
    "material.editar": "Abre o material escolhido para editar.",
    "secao.editar": "Abre a seção escolhida para editar.",
    "vigas.editar": "Abre os dados da viga escolhida.",
    "vigas.apoios": 'Em cada encontro de vigas sem pilar, diga qual viga apoia em qual.',
    "pilares.editar": "Abre os dados do pilar escolhido.",
    "pilares.nascer_morrer": "Pavimentos onde o pilar escolhido nasce e morre.",
    "lajes.editar": "Abre os dados da laje escolhida.",
    "lajes.aberturas": "Desenhe uma abertura na laje escolhida.",
    "colocar.pilar.ponto": "Cada clique lança um pilar no ponto. Esc sai.",
    "colocar.pilar.janela": 'Clique dois cantos opostos: um pilar em cada cruzamento de eixos dentro da janela que ainda não tem pilar.',
    "colocar.viga.linha": "Clique o início e o fim: uma viga por par de cliques.",
    "colocar.viga.cadeia": "Cada clique é um vértice; as vigas seguem encadeadas até o Enter.",
    "colocar.laje.contorno": "Clique os vértices do contorno da laje; Enter fecha.",
    "colocar.laje.ponto_interno": "Clique dentro do contorno formado pelas vigas: a laje ocupa a região.",
    "colocar.laje.retangulo": "Clique dois cantos opostos: a laje é o retângulo.",
}
