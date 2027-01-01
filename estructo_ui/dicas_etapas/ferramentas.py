"""Dicas dos botões: Ferramentas (I2 da revisão do código, 10/12/2026: um arquivo por
etapa; `dicas_botoes.DICAS_BOTOES` junta todos)."""
from __future__ import annotations

DICAS = {
    # --- Ferramentas ----------------------------------------------------------------------------------------------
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
    "calculadora.mef": "Análise por elementos finitos 2D e 3D, fora do modelo: desenhe barras, paredes e lajes, vincule, "
                       "carregue e veja esforços e tensões.",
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
    "calculadora.reservatorio": "Calculadora de reservatório enterrado, semienterrado, apoiado ou suspenso, de 1 a várias "
                                "células, com modelos prontos; lança no modelador.",
    "calculadora.muro": "Calculadora de muro de arrimo em L (motor do MuroCalc): estabilidade e armação, fora do modelo.",
    "calculadora.puncao": "Calculadora de punção em laje lisa (motor do PunçãoCalc), fora do modelo.",
    "calculadora.estaca": "Calculadora de estaca isolada pela sondagem SPT (motor do FundaCalc), fora do modelo.",
    "calculadora.molas": "Calculadora de molas de fundação (sapata ou bloco até 4 estacas) pela sondagem, fora do modelo.",
    "calculadora.laje": "Calculadora de laje maciça retangular sobre vigas (grelha e armadura das lajes), fora do modelo.",
    "calculadora.chumbamento": "Calculadora de chumbamento químico de barras da viga em concreto existente (ancoragem "
                               "por aderência da NBR 6118, procedimento França 9406), fora do modelo.",
    "calculadora.dente": "Calculadora da ponta de viga pré-moldada, com dente Gerber ou apoiada sem recorte (NBR 9062), fora do modelo",
    "calculadora.calice": "Calculadora do cálice de fundação do pilar pré-moldado, em bloco ou em sapata (NBR 9062), fora do modelo",
    "calculadora.consolo": "Calculadora de consolo curto ou muito curto com almofada de elastômero (NBR 9062), fora do "
                           "modelo.",
    "calculadora.ligacao": "Calculadora da ligação viga-pilar pré-moldada: αR, classe e momento limite da NBR 9062 e o fator de engaste f "
                           "do pórtico, fora do modelo.",
    "calculadora.furo_viga": "Calculadora de furo em viga: dispensa da verificação, seção com o furo e reforço (NBR 6118, "
                             "13.2.5.1), fora do modelo.",
    "calculadora.perfil_metalico": "Calculadora de perfil metálico laminado, soldado, tubular ou dobrado: esforços, flecha, aproveitamento, "
                                   "terça com sucção e o perfil mais leve (NBR 8800 e NBR 14762), fora do modelo.",
    "calculadora.ligacao_metalica": "Calculadora de ligação metálica por elementos finitos: chapa de topo, viga soldada, chapa simples, "
                                    "cantoneiras, emendas, placa de base e nó de treliça (NBR 8800), fora do modelo.",
    "calculadora.travessas": "Calculadora das travessas que unem dois perfis U ou I e das chapas entre dois perfis encostados: esforços, solda ou "
                             "parafusos e detalhe (NBR 8800 e EN 1993-1-1), fora do modelo.",
    "calculadora.vento": "Calculadora de vento (NBR 6123): pressões, forças e sucções locais em galpões, telhados múltiplos, "
                         "coberturas isoladas, muros, reservatórios, silos, chaminés, cúpulas, barras, cabos, treliças e torres, fora do modelo.",
    "calculadora.unidades": "Conversor de unidades: força, momento, tensão, carga, peso específico, aço e outras.",
    "calculadora.escada": "Calculadora de escada lisa (lance biapoiado armado como laje), fora do modelo.",
    "calculadora.escada_especial": "Escada helicoidal, em L ou em U com patamar, em balanço ou com viga central: esforços "
                                   "e deslocamentos por elementos finitos de casca, fora do modelo e sem armaduras.",
}
