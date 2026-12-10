"""Dicas dos botões: BIM e geotecnia (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

from estructo_ui.dicas_etapas.comum import CTRL_Z

DICAS = {
    # --- BIM e geotecnia ------------------------------------------------------------------------------------------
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
}
