"""Explicação própria dos comandos ainda em construção e dos comandos do Arquivo, da barra superior e das etapas
(IU.5, thread «Melhorar interface e usabilidade», 28/11/2026). Antes, esses comandos caíam numa frase genérica («Abre X:
preencha ou confira os campos e confirme com OK»), que nem dizia o que o comando faz. Agora cada um diz o que faz (ou o
que vai fazer, se ainda está em construção). A ajuda F1 mostra a situação real ao lado: pronto ou em construção."""
from __future__ import annotations

# Comandos que já funcionam, fora do ribbon (Arquivo, barra superior, barra de estado).
DICAS_GERAIS = {
    "projeto.novo": "Cria um projeto novo pelo assistente (obra, unidades, primeiro edifício) e abre os dados do "
                    "edifício. Se o projeto aberto tiver alterações, pergunta antes.",
    "projeto.abrir": "Abre um projeto gravado. O projeto aberto é fechado; se tiver alterações, pergunta antes.",
    "projeto.salvar": "Grava o projeto aberto. Na primeira vez, pergunta o nome e a pasta.",
    "programa.configuracoes": "Preferências do programa neste computador: tema, tamanho do texto, unidades de "
                              "projetos novos, salvamento automático, pastas, IA e atalhos.",
    "programa.ajuda": "Esta ajuda: todos os comandos, com o que cada um faz, onde fica, o atalho e se já está "
                      "pronto. F1 com o mouse sobre um botão abre direto nele.",
    "programa.sobre": "Versão do programa e as novidades de cada versão.",
    "programa.pesquisar": "Acha pelo nome um comando, um critério ou um pavimento.",
    "modelagem.capturas": "Menu das capturas do cursor na planta (ponta, meio, interseção...) e do modo ortogonal.",
}

# O que cada etapa reúne (barra de etapas).
DICAS_ETAPAS = {
    "etapa.1": "Dados do projeto e dos edifícios: obra, pavimentos, materiais, durabilidade, incêndio e critérios.",
    "etapa.2": "Modelador: lançamento de pilares, vigas, lajes, fundações e desenho da planta de cada pavimento.",
    "etapa.3": "Cargas verticais e ações horizontais (vento, desaprumo), casos e combinações.",
    "etapa.4": "Processamento do edifício e os resultados da análise: pórtico, grelhas, esforços e deslocamentos.",
    "etapa.5": "Dimensionamento de vigas, pilares, lajes e fundações pelo processamento, com resultados e avisos.",
    "etapa.6": "Detalhamento das armaduras e o editor de armaduras de cada elemento.",
    "etapa.7": "Folhas, plantas de fôrmas, tabelas, anotações, lista de emissão e memorial.",
    "etapa.8": "Troca com outros programas: TQS, IFC e compatibilização.",
    "etapa.9": "Contenções, sondagens e muros de arrimo.",
    "etapa.10": "Vigas e lajes protendidas: cabos, perdas, dimensionamento e detalhe.",
    "etapa.11": "Editores, calculadoras de elemento isolado, estilos, bibliotecas e utilitários do projeto.",
}

# Comandos ainda em construção: o que vão fazer. O botão fica no lugar onde vai morar.
DICAS_EM_CONSTRUCAO = {
    "fundacoes.predimensionar_selecao": "Vai pré-dimensionar as fundações dos pilares selecionados pela carga "
                                        "estimada.",
    "fundacoes.predimensionar_todos": "Vai pré-dimensionar as fundações de todos os pilares do pavimento de fundação.",
    "fundacoes.pilares_associados": "Vai propor fundação associada para pilares próximos cujas fundações se "
                                    "sobrepõem.",
    "modelagem.cargas": "Vai reunir num só lugar o lançamento das cargas do pavimento (área, linha e pontual).",
    "cargas.area_viga_faixa": "Vai lançar carga por área sobre uma viga-faixa.",
    "cargas.pilares": "Vai lançar cargas concentradas no topo dos pilares escolhidos.",
    "cargas.peitoris": "Vai lançar a carga linear de peitoris sobre vigas e lajes.",
    "cargas.empuxo": "Vai lançar o empuxo de terra sobre paredes e vigas de contenção.",
    "cargas.movel": "Vai lançar carga móvel (veículos) sobre lajes e vigas.",
    "cargas.importar": "Vai importar cargas concentradas de uma planilha.",
    "cargas.reservatorios": "Vai lançar a carga de água dos reservatórios pelo volume.",
    "modelagem.combinacoes": "Vai mostrar e editar as combinações de ações do edifício (NBR 8681).",
    "analise.acoes": "Vai reunir os dados das ações horizontais do edifício.",
    "cargas.vento": "Vai abrir os dados de vento do edifício (NBR 6123).",
    "cargas.desaprumo": "Vai abrir os dados de desaprumo do edifício (NBR 6118, item 11.3.3.4.1).",
    "analise.estabilidade": "Vai mostrar a estabilidade global do edifício (γz e α) por combinação.",
    "dimensionamento.vigas.processar_selecionados": "Vai dimensionar só as vigas selecionadas.",
    "dimensionamento.vigas.por_que": "Vai explicar a armadura da viga escolhida: o esforço e a verificação que a "
                                     "definiram.",
    "dimensionamento.vigas.memorial": "Vai gerar o memorial de cálculo das vigas.",
    "dimensionamento.pilares.processar_selecionados": "Vai dimensionar só os pilares selecionados.",
    "dimensionamento.pilares.por_que": "Vai explicar a armadura do pilar escolhido: o esforço e a verificação que a "
                                       "definiram.",
    "dimensionamento.pilares.memorial": "Vai gerar o memorial de cálculo dos pilares.",
    "dimensionamento.lajes.processar": "Vai dimensionar as lajes pela grelha de cada pavimento.",
    "dimensionamento.lajes.processar_selecionados": "Vai dimensionar só as lajes selecionadas.",
    "dimensionamento.lajes.resultados": "Vai mostrar a tabela de resultados das lajes.",
    "dimensionamento.lajes.por_que": "Vai explicar a armadura da laje escolhida.",
    "dimensionamento.lajes.memorial": "Vai gerar o memorial de cálculo das lajes.",
    "dimensionamento.fundacoes.processar_selecionados": "Vai dimensionar só as fundações selecionadas.",
    "dimensionamento.fundacoes.por_que": "Vai explicar as dimensões e a armadura da fundação escolhida.",
    "dimensionamento.fundacoes.memorial": "Vai gerar o memorial de cálculo das fundações.",
    "dimensionamento.outros.processar": "Vai dimensionar escadas, reservatórios e demais elementos.",
    "dimensionamento.outros.processar_selecionados": "Vai dimensionar só os elementos selecionados desse grupo.",
    "dimensionamento.outros.resultados": "Vai mostrar os resultados de escadas, reservatórios e demais elementos.",
    "dimensionamento.outros.por_que": "Vai explicar a armadura do elemento escolhido.",
    "dimensionamento.outros.memorial": "Vai gerar o memorial de cálculo desses elementos.",
    "protensao.cabos": "Vai lançar e editar os cabos de protensão do pavimento.",
    "dimensionamento.protensao.processar": "Vai dimensionar as vigas e lajes protendidas do edifício.",
    "dimensionamento.protensao.processar_selecionados": "Vai dimensionar só os elementos protendidos selecionados.",
    "dimensionamento.protensao.resultados": "Vai mostrar os resultados dos elementos protendidos.",
    "dimensionamento.protensao.por_que": "Vai explicar a protensão e a armadura do elemento escolhido.",
    "dimensionamento.protensao.memorial": "Vai gerar o memorial de cálculo da protensão.",
    "armaduras.colisoes": "Vai procurar barras que se cruzam entre elementos (viga com pilar, viga com viga).",
    "armaduras.reconciliar": "Vai comparar o detalhe editado à mão com o cálculo novo e mostrar o que mudou.",
    "documentacao.vistas": "Vai criar vistas (cortes e elevações) para pôr nas folhas.",
    "detalhamento.pranchas": "Vai distribuir os desenhos nas pranchas automaticamente.",
    "documentacao.cotas": "Vai cotar a planta de fôrmas automaticamente.",
    "documentacao.textos": "Vai pôr os textos de identificação dos elementos na planta automaticamente.",
    "documentacao.lista_ferros": "Vai gerar a lista de ferros do edifício.",
    "bim.exportar_ifc": "Vai gravar o edifício em IFC4 para os outros programas BIM.",
    "bim.importar_ifc": "Vai trazer um modelo IFC de outra disciplina como referência.",
    "bim.bcf": "Vai ler e responder as pendências de compatibilização no formato BCF.",
    "geotecnia.memorial": "Vai gerar o memorial de cálculo da contenção.",
    "protensao_isolada.viga": "Vai criar uma viga protendida isolada, fora do edifício.",
    "protensao_isolada.perdas": "Vai calcular as perdas de protensão da viga isolada.",
    "protensao_isolada.dimensionar": "Vai dimensionar a viga protendida isolada.",
    "protensao_isolada.detalhar": "Vai detalhar a viga protendida isolada.",
    "protensao_isolada.memorial": "Vai gerar o memorial da viga protendida isolada.",
    "ferramentas.folhas": "Vai editar os modelos de folha (formato, margens, carimbo).",
    "ferramentas.listagens": "Vai editar os modelos das listagens e tabelas.",
    "ferramentas.carimbos": "Vai editar os carimbos do escritório.",
    "ferramentas.notas": "Vai editar as notas padrão das folhas.",
    "calculadora.laje": "Calculadora de laje isolada, fora do modelo.",
    "calculadora.puncao": "Calculadora de punção (motor do CalcPunc), fora do modelo.",
    "calculadora.muro": "Calculadora de muro de arrimo (motor do MuroCalc), fora do modelo.",
    "calculadora.escada": "Calculadora de escada isolada, fora do modelo.",
    "calculadora.viga_protendida": "Calculadora de viga protendida isolada, fora do modelo.",
    "calculadora.laje_protendida": "Calculadora de laje protendida isolada, fora do modelo.",
}
