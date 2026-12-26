"""Dicas dos botões: BIM e geotecnia (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

from estructo_ui.dicas_etapas.comum import CTRL_Z

DICAS = {
    # --- BIM e geotecnia ------------------------------------------------------------------------------------------
    "bim.compatibilizacao": "Anotações de compatibilização com as outras disciplinas.",
    "bim.importar_ifc": "Abre o 3D da compatibilização e carrega o IFC de outra disciplina (arquitetura, hidráulica, "
                        "sanitário, elétrica…) na mesma origem da estrutura.",
    "bim.edificio_do_ifc": "Cria no projeto um edifício metálico com o IFC de fabricação: pilares, vigas e, em cada peça, as chapas, os furos e os "
                           "parafusos do arquivo, que saem iguais nas pranchas de montagem e fabricação. O arquivo revisado atualiza o edifício "
                           "que já existe, sem trocar as marcas.",
    "bim.interferencias": "Confere a estrutura contra os IFC das outras disciplinas (tubos, dutos, eletrocalhas, "
                          "paredes) e cria uma anotação de compatibilização para cada interferência nova, com a "
                          "marcação no ponto, na disciplina do IFC.",
    "bim.exportar_ifc": "Grava a estrutura em IFC4, em sólidos com os encontros cortados, e os objetos de volumetria com "
                        "a classe e os atributos deles: um andar por pavimento e origem compartilhada, para o Revit, o "
                        "Navisworks, o Solibri ou o Trimble Connect.",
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
    "bim.importar_tqs": "Obra feita no TQS, 1º passo: cria uma obra nova com o edifício de uma pasta do TQS (plantas, pilares, vigas, "
                       "lajes, escadas e cargas). A obra aberta não muda.",
    "bim.enviar_tqs": "Calcular no TQS, 1º passo: grava numa pasta nova, fora do TQS, o que o Modelador precisa para montar este "
                     "edifício e o MONTAR-NO-TQS.bat, que monta e processa na V26 com dois cliques.",
    "bim.trazer_tqs": "Calcular no TQS, 2º passo: acha o edifício que o MONTAR-NO-TQS.bat montou e processou, confere a montagem e "
                     "abre a comparação dos resultados do TQS com os do Estructo.",
    "bim.atualizar_original_tqs": "Calcular no TQS, 3º passo: traz para este edifício o que foi mudado no TQS depois do envio (seções, posições, "
                                 "espessuras, cargas, elementos novos e apagados). Um Ctrl+Z desfaz.",
    "bim.conferir_montagem_tqs": "Calcular no TQS: confere, com folga de 1 mm, se as plantas, pilares, vigas e lajes lançadas no TQS são as "
                                "deste edifício (o «Trazer resultados» já faz isso). Não grava nada.",
    "bim.conferir_tqs": "Obra feita no TQS, 3º passo: compara, por bitola, o peso de aço de cada detalhe importado do TQS com o da "
                       "armação calculada pelo Estructo. Não grava nada.",
    "bim.levar_tqs_editor": "Armaduras do TQS: as posições do TQS que conferem com a tabela de ferros dele viram ferros do editor (origem "
                           "«importado do TQS»); o Processar não refaz o detalhe. As que divergem seguem travadas.",
    "bim.promover_tqs": "Armaduras do TQS: os elementos que vieram só como desenho do DXF (sem o DWG nativo) viram ferros quando "
                       "conferem com a tabela de ferros do DXF (hoje, as sapatas). Os demais seguem como desenho.",
    "bim.conferir_forma_tqs": "Obra feita no TQS, 2º passo: confere cada planta importada com a fôrma do TQS (FOR<nnnn>.DXF ou .DWG): "
                             "pilares, vigas, lajes, sapatas e cotas. Dois cliques numa diferença levam até ela. Não grava nada.",
    "bim.comparar_tqs": "Calcular no TQS: compara os resultados do TQS (listagens da pasta do edifício) com os do Estructo, vigas por "
                       "vão e pilares por lance, com as tolerâncias (o «Trazer resultados» já abre esta janela).",
    "bim.importar_tekla": "Lê o modelo aberto no Tekla Structures neste computador e cria uma obra nova com os níveis, os eixos, os "
                          "pilares, as vigas, as lajes e as barras de aço dele. O modelo do Tekla não muda. As cargas são "
                          "lançadas depois, no Estructo.",
    "bim.atualizar_tekla": "Compara este edifício com o modelo aberto no Tekla Structures e traz o que mudou lá: seções, posições, furos e "
                           "peças novas. Mostra a lista antes de aplicar; as cargas e os critérios ficam. Um Ctrl+Z desfaz.",
    "bim.enviar_tekla": "Cria este edifício no modelo aberto no Tekla Structures, com peças nativas. Num segundo envio, as mesmas "
                        "peças são atualizadas, sem duplicar; nas que foram feitas no Tekla só a seção muda. Salve depois no Tekla.",
    "volumetria.trelica": "Clique os dois apoios, como numa viga, na planta ou no 3D. Depois a janela abre com o vão e a "
                          "direção já preenchidos, para escolher a tipologia, os montantes e as alturas. " + CTRL_Z,
    "volumetria.selecionar_grupo": "Seleciona todos os objetos do grupo de volumetria do objeto escolhido.",
    "volumetria.desagrupar": "Desfaz o grupo de volumetria escolhido; os objetos ficam soltos. " + CTRL_Z,
    "volumetria.uniao": "Junta os sólidos selecionados num só. Os originais ficam guardados: Separar os devolve. " + CTRL_Z,
    "volumetria.diferenca": "Tira de um sólido os outros selecionados (furos, rebaixos). Pergunta qual fica; Separar "
                            "devolve os originais. " + CTRL_Z,
    "volumetria.intersecao": "Deixa só a parte comum aos sólidos selecionados. Separar devolve os originais. " + CTRL_Z,
    "volumetria.separar": "Desfaz a união, a diferença ou a interseção selecionada: os sólidos de origem voltam, na "
                          "posição atual do conjunto. " + CTRL_Z,
    "piscinas.parede": "Lança a parede de concreto da piscina como uma viga: cada clique é um vértice da linha média. "
                       "Enter ou botão direito concluem, U desfaz o ponto. Espessura, altura e desnível no painel.",
    "piscinas.criar": "Junta numa piscina as paredes, as lajes de fundo, as escadas e os enchimentos selecionados "
                      "(o conjunto que se calcula junto: água, empuxo do solo e base sobre solo elástico).",
    "piscinas.corte": "Traça um corte da piscina na posição desejada em planta: dois cliques dão a linha (paralela a x "
                      "ou a y). O detalhe da piscina sai com os cortes traçados, no lugar dos A-A e B-B automáticos.",
    "piscinas.reservatorio": "Abre a calculadora de reservatórios; «Lançar no modelador» leva o reservatório à planta, no "
                             "ponto clicado.",
    "piscinas.calcular": "Calcula a piscina selecionada (ou a única do pavimento): água e empuxo com ela vazia e "
                         "cheia, tensões no solo na base sobre laje elástica, flutuação e armaduras.",
    "geotecnia.muro_arrimo": "Lança o muro como uma viga: cada clique é um vértice da linha de lançamento. Enter "
                             "conclui, U desfaz o vértice, Esc sai.",
}
