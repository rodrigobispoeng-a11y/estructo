"""Memória de cálculo do trecho CORTINA (item 8.23) — cálculo puro, sem Streamlit.

Monta as SEÇÕES/BLOCOS (mesmo formato de `murocalc.memoria`, que a tela e o PDF só desenham) a
partir de `murocalc.cortina.verificacao.analisar_cortina` — os checks dos itens 8.4–8.17, com a
memória que cada um já traz, e o `resumo` dos Resultados (item 8.22). Nada é recalculado de forma
diferente da API: os quadros só leem os resultados (ficha, esforços, flexão, cortante, fissuração,
deslocamento, ruptura hidráulica, geometria) e os diagramas de pressão vêm de
`pressoes.pressoes_trecho` do mesmo cenário de água que governa a ficha (o mesmo que
`verificacao._diagrama_pressoes` usa).

As referências internas do desenvolvimento saem do texto (`limpar`, mais os padrões próprios da
cortina — "hip. 2" de uma dúvida, "item 8.7" solto); as dúvidas citadas viram frases de obra na
lista "Hipóteses adotadas (a confirmar pelo engenheiro)" (`HIPOTESES_CORTINA`, sem o número).
"""
from __future__ import annotations

import re

from estructo.fundacoes.cortinas.motor import memoria as M
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor import unidades as _U

TITULO_CORTINA = 'Cortina de estacas'
TITULOS_CORTINA = (
    'Dados da cortina e do trecho', 'Critérios adotados', 'Pressões de terra e água', 'Ficha',
    'Larguras de cálculo por estaca', 'Esforços na estaca', 'Conferência da ficha',
    'Seção circular (NBR 6118:2026)',
    'Fissuração (ELS-W)', 'Processo executivo (NBR 6122:2022)', 'Vedação',
    'Secantes — sobreposição no pé', 'Viga de coroamento', 'Deslocamento do topo',
    'Ruptura hidráulica de fundo', 'Espaçamento real das estacas', 'Verificação externa',
    'Hipóteses adotadas e pendências')
SUBTITULO_HIPOTESES = 'Hipóteses adotadas (a confirmar pelo engenheiro)'
# item 8.37b (revisão 2; D-153): título da seção 13 quando a fase mostrada tem apoios
TITULO_DESLOCAMENTO_APOIOS = 'Deslocamento máximo da estaca'
NAO_APLICAVEL = 'Não aplicável'

REFERENCIAS_CORTINA = (
    'ABNT NBR 9061:1985 — Segurança de escavação a céu aberto.',
    'DAS, B. M. Principles of Foundation Engineering. 7. ed. Cengage, 2011 (cap. 9: cortinas '
    'em balanço; ruptura hidráulica).',
    'BOWLES, J. E. Foundation Analysis and Design. 5. ed. McGraw-Hill, 1996 (cap. 13).',
    'HACHICH, W. et al. Fundações: teoria e prática. 2. ed. Pini, 1998 (estruturas de '
    'contenção; método de Blum).',
    'PADFIELD, C. J.; MAIR, R. J. Design of retaining walls embedded in stiff clay. CIRIA '
    'Report 104, 1984.',
    'GABA, A. R. et al. Embedded retaining walls — guidance for economic design. CIRIA C580, '
    '2003.',
    'WEISSENBACH, A.; HETTLER, A. Baugruben — Berechnungsverfahren. 2. ed. Ernst & Sohn, 2011; '
    'EAB — Recommendations on Excavations, 3. ed., 2014 (R 14).',
    'FELTHAM, I. Shear in reinforced concrete piles and circular columns. The Structural '
    'Engineer, 2004.',
    'TERZAGHI, K. Theoretical Soil Mechanics. Wiley, 1943 (ruptura hidráulica de fundo); '
    'Evaluation of coefficients of subgrade reaction. Géotechnique, 1955.',
    'BJERRUM, L.; EIDE, O. Stability of strutted excavations in clay. Géotechnique, 1956.',
    'OU, C.-Y. Deep Excavation: Theory and Practice. Taylor & Francis, 2006 (cap. 7: '
    'viga sobre fundação elástica; análise por etapas). ISBN 978-0-415-40330-6.',
    'BECCI, B.; NOVA, R. Un metodo di calcolo automatico per il progetto di paratie. Rivista '
    'Italiana di Geotecnica, 1, p. 33–47, 1987.',
)

# ---------------------------------------------------------------- hipóteses em linguagem de obra
# Uma frase por dúvida registrada no desenvolvimento da cortina, sem o número (mesmo papel de
# `memoria.HIPOTESES_OBRA`): a lista do trecho cita só as dúvidas que os checks referenciaram.
HIPOTESES_CORTINA = {
    62: 'estabilidade global (ruptura geral do maciço) não calculada pelo programa: verificação '
        'externa, a fazer à parte com o fator de segurança mínimo da NBR 11682:2009.',
    64: 'a cortina é um tipo de trecho do projeto, ao lado dos muros em L, calculada com as suas '
        'próprias entradas.',
    65: 'ficha calculada pelo método completo (equilíbrio de forças e de momentos com a inversão das '
        'pressões abaixo do ponto de rotação; padrão; decisão do engenheiro); Blum simplificado '
        'calculado só como informativo, sem governar (regra editável em Critérios).',
    66: 'segurança da ficha por fator sobre o empuxo passivo (Fp = 1,5, padrão alinhado ao EC7/GEO5, '
        'limite inferior da faixa usual 1,5 a 2,0) ou, se escolhido, γ = 1,4 sobre a ficha — valores '
        'da literatura (Padfield & Mair; Das; Bowles), não normativos.',
    67: 'momentos e cortantes característicos = os maiores entre o equilíbrio de projeto (passivo '
        'reduzido) e o de passivo pleno com a ficha adotada; Md = γf·Mk.',
    68: 'estacas espaçadas: empuxo ativo e água na largura do espaçamento s; empuxo passivo na '
        'largura efetiva de Weißenbach (EAB), limitada a s — expressão transcrita de fontes '
        'secundárias, a conferir no original.',
    69: 'sem vedação, vão livre entre estacas de até 0,3·D aceito por arqueamento (padrão, decisão do '
        'engenheiro; sem valor normativo, editável em Critérios); a vedação de concreto projetado, '
        'quando houver, é dimensionada sob a pressão ativa plena, sem redução por arqueamento.',
    70: 'secantes: estacas primárias (sem armadura) fora da resistência e da rigidez; sobreposição '
        'no pé reduzida pela tolerância de verticalidade.',
    71: 'classe do concreto e γc da estaca pelo tipo de estaca e pela CAA (NBR 6122:2022, 8.6.3 e '
        'Tabela 4), aplicados também à flexão e ao cortante; '
        'cobrimento da estaca de 45 mm (padrão; decisão do engenheiro).',
    72: 'armadura mínima da estaca = a maior entre a de peça fletida e a de pilar (0,4 % da seção), '
        'com as regras de detalhamento de pilar.',
    73: 'cortante na seção circular pela menor resistência entre duas leituras de bw e d (Feltham e '
        'quadrado de mesma área); espiral contada pela componente do passo, sem ganho de '
        'confinamento.',
    74: 'cortina permanente (escolha do trecho; o padrão é provisória), com a verificação de abertura '
        'de fissuras; "provisória" desliga só essa verificação.',
    75: 'água hidrostática dos dois lados, sem perda de carga por percolação (maior pressão '
        'líquida); ruptura hidráulica de fundo com FS mínimo de 2,0.',
    76: 'sobreescavação não prevista desligada (padrão; decisão do engenheiro); ligada, 10 % de H '
        '(até 0,50 m) somada à escavação (EN 1997-1, 9.3.2.2; CIRIA C580); pressão mínima de fluido '
        'equivalente de 5 kPa/m nas camadas com c\' > 0 (padrão; decisão do engenheiro; CIRIA C580).',
    77: 'deslocamento do topo estimado pela viga sobre apoio elástico (o balanço engastado no ponto '
        'de rotação fica informativo; padrão, decisão do engenheiro), com rigidez reduzida '
        '0,7·Ec·Ic (padrão; proposta aceita pelo engenheiro); '
        'limite H/200: aviso até 3 vezes o limite e "Não atende (ELS — deslocamento)" acima, salvo '
        '"deslocamento não governa" (decisão do engenheiro).',
    78: 'viga de coroamento sem carga calculada na cortina em balanço: dimensões e armaduras mínimas '
        'construtivas e ancoragem das barras da estaca.',
    79: "empuxo passivo por Coulomb com δ limitado a φ'/3 (padrão; decisão do engenheiro); com "
        "Rankine, δ = 0.",
    80: 'estaca verificada à flexo-compressão com a força normal do peso próprio da estaca acima da '
        'seção (só até o fundo da escavação) e da viga de coroamento, com γf = 1,0 (ação favorável; 1,4 no '
        'ramo só aço, onde a compressão reduz o MRd) e sem atrito lateral (decisão '
        'do engenheiro); a capacidade axial da estaca não é verificada.',
    81: 'estabilidade global do conjunto cortina + maciço e ruptura de fundo em argila mole não '
        'calculadas: verificação externa (NBR 11682:2009; NBR 9061), com parâmetros drenados.',
    82: 'estacas distribuídas do início ao fim do trecho, com o espaçamento ajustado para baixo '
        '(s real ≤ s informado); estaca de canto comum contada uma vez.',
    83: 'cotas da cortina no referencial da cota do fundo da escavação; NA dos dois lados como '
        'cotas absolutas.',
    84: 'cobrimento da estaca de no mínimo 45 mm; nas secantes, 2·s não menor que o maior diâmetro; '
        'viga de coroamento pelo menos tão larga quanto a estaca.',
    85: 'secantes com estaca armada nas duas pontas do trecho; o espaçamento real (ajustado) vale em '
        'todas as verificações.',
    86: "perfil de camadas com a última camada prolongada até o pé; coesão desprezada no empuxo "
        "ativo; com coesão no ativo, zonas de tração sem água em camada com φ' > 0 e com água até o fundo de cálculo em camada com φ' = 0; Fp "
        "aplicado também à coesão do passivo.",
    87: 'ficha medida do fundo de projeto, com o equilíbrio no fundo de cálculo (com a '
        'sobreescavação); passivo do lado contido abaixo do ponto de rotação também reduzido por '
        'Fp; inversão linear das pressões abaixo do ponto de rotação.',
    88: 'Blum: acréscimo de 20 % medido a partir do fundo de projeto (inclui a sobreescavação); a '
        'contraforça concentrada é verificada contra a contrapressão disponível e reprova se não '
        'for mobilizada.',
    89: 'resultados por estaca armada com as larguras de cálculo de cada tipo (espaçada e '
        'justaposta: s; secante: 2·s); água como diferença líquida entre os dois lados; espaçamento '
        'real do trecho.',
    90: 'esforços do método completo da ficha (padrão), com a envoltória dos cenários de água; γf '
        'único, o maior entre os do empuxo, da sobrecarga e da água presentes.',
    91: 'ruptura hidráulica de fundo pelo prisma de Terzaghi com perda de carga linear (cortina '
        'isolada em escavação larga, solo homogêneo); o modelo fica contra a segurança em escavação '
        'estreita, com camada menos permeável no fundo ou com anisotropia — nesses casos, rede de '
        'fluxo.',
    92: 'flexão da seção circular com barras discretas na pior orientação; espaçamentos de pilar.',
    93: 'eficiência da espiral (π/4)·cos β no cortante, sem confinamento; passo máximo pelas regras '
        'de pilar e de cortante.',
    94: 'abertura de fissuras na combinação frequente (ψ1·q), estádio II com barras discretas e área '
        'crítica em setor de coroa.',
    95: 'γc da tabela de estacas da NBR 6122:2022 também na flexão e no cortante da cortina (reduz a '
        'capacidade); na hélice contínua, comprimento armado a confirmar com o executor.',
    96: 'vedação de concreto projetado rente à face escavada, como laje contínua entre estacas sob a '
        'pressão ativa plena e a água líquida (vedação estanque); tela única centrada.',
    97: 'secantes: desvios opostos das duas estacas contados da plataforma de perfuração; '
        'sobreposição no pé estritamente positiva.',
    98: 'viga de coroamento com o concreto dos materiais e cobrimento próprio; com 4 ramos, dois estribos fechados iguais com 2/3 da largura '
        'de eixos, deslocados (hipótese do projeto; a norma não fixa), desenhados na mesma estação (só representação), com barra em todo canto, decisão do engenheiro, e as demais simétricas entre elas (hipótese do projeto); '
        'gancho no maior vão entre barras e, na flexão horizontal, 2 ramos horizontais (hipótese conservadora); ancoragem reta das barras da '
        'estaca na altura disponível da viga, com As,calc/As,ef = 1.',
    99: 'deslocamento na combinação frequente; balanço engastado no ponto de rotação mais fundo; '
        'módulo do concreto com αE = 0,7; coeficientes de reação horizontal (nh, kh) informados por '
        "camada ou, sem eles, por correlações (Terzaghi por φ', também com c' > 0; Davisson com "
        "φ' = 0; argila mole por escolha ou su < 25 kPa) — a conferir.",
    11: 'γsat inicial de 20 kN/m³ ao ligar o NA é valor usual, não normativo — confirmar por ensaio '
        'ou sondagem.',
    29: 'peso específico da água 10 kN/m³; abaixo do NA, empuxo do solo com o peso submerso mais a '
        'pressão hidrostática integral, dos dois lados da cortina.',
    100: 'pré-dimensionamento por busca em listas de diâmetros e espaçamentos usuais (prática de '
         'mercado, não norma).',
    105: 'cada verificação da cortina mostra a memória da sua etapa de cálculo; erro numa etapa '
         'vira "Não verificado" sem esconder as outras.',
    106: 'deslocamento do topo acima do limite e até 3 vezes ele conta como aviso nas contagens; '
         'acima de 3 vezes, "Não atende (ELS — deslocamento)".',
    108: 'NA do lado contido acima do fundo sem NA informado do lado escavado (ou abaixo do fundo): '
         'calculados os cenários com água no fundo e com o lado escavado seco; adotado o que '
         'governa.',
    111: 'padrões de armadura da estaca, espiral, viga e tela escolhidos para atender às '
         'verificações; não são normativos.',
    118: 'espaçamento real (ajustado ao comprimento do trecho) verificado: estacas justapostas que se '
         'cortam, espaçadas sem vão livre ou secundárias das secantes que se cortam reprovam.',
    # item 8.29: só a lista sem o trecho usa esta frase; com o trecho, os valores de cada critério
    # já estão nas frases de critério (65, 66, 69, 76, 77) e a 138 sai (frase_condicional → None)
    138: 'padrões dos critérios da cortina revistos: Fp 1,5, sem pressão mínima de fluido '
         'equivalente e sobreescavação de 10 % de H alinhados ao EC7/GEO5; método completo com Blum '
         'informativo e vão sem vedação até 0,3·D por decisão do engenheiro; EI 0,7·Ec·Ic por '
         'proposta aceita pelo engenheiro; os valores de cada trecho estão nas suas hipóteses.',
    # item 8.37e (D-155): padrões revistos pelo engenheiro em 2026-10-29
    155: 'padrões da cortina revistos por decisão do engenheiro: passivo por Coulomb (δ limitado a '
         "φ'/3), sobreescavação desligada, flexão da estaca pela parábola-retângulo sem o fator 0,9 e "
         'com a força normal do peso próprio, cobrimento de 45 mm, sem fissuração por padrão, deslocamento '
         'pela viga sobre apoio elástico e espaçamento livre de 70 mm entre barras; os valores de '
         'cada trecho estão nas suas hipóteses.',
    # item 8.32 (P1): fendas de tração com água, pressão mínima e trava de coerência
    144: "com c' no empuxo ativo: água nas fendas de tração só em camada com φ' = 0 e só até o fundo de cálculo (H + ΔH; padrão, "
         "decisão do engenheiro), pressão mínima de fluido equivalente de 5 kPa/m em envoltória ponto "
         "a ponto com o solo e a água na fenda (CIRIA C580) e comparação com o caso c' = 0 no ativo, "
         "sem água na fenda (aviso quando a hipótese de fenda dá momento maior).",
    # item 8.34 (P4): origem de Mk/Vk (frase condicional; esta é a da opção B, o padrão)
    146: 'Hipótese adotada para os esforços (opção B, padrão; decisão do engenheiro): momento e cortante '
         'característicos do equilíbrio-limite com o passivo pleno (Fp = 1); a viga sobre molas só informa; '
         'a ficha continua com o fator de segurança; Md = γf·Mk.',
    # item 8.36 (P6): momento de serviço e domínio do wk (frase condicional: provisória não tem)
    152: 'momento de serviço do equilíbrio-limite com o passivo pleno (Fp = 1), na combinação frequente (decisão '
         'do engenheiro) '
         '(nunca o equilíbrio com o fator de segurança no passivo); com tensão na armadura acima de fyk '
         'a seção plastifica em serviço e a abertura de fissuras não é calculada (Não atende); acima de '
         '0,8·fyk, aviso de tensão de serviço elevada.',
    # item 8.37 (P2): situações de projeto e viga sobre molas (com apoios e método (b) do deslocamento)
    207: "repouso das molas nas camadas com coesão pelo menor entre 1 − sen φ' (Jaky) e ν/(1 − ν) (teoria da "
         'elasticidade, ν 0,30 por padrão): pressão inicial menor e esforços maiores, a favor da segurança.',
    153: 'viga sobre molas (deslocamento e fases com apoios) carregada abaixo do fundo pela diferença '
         "das pressões iniciais dos dois lados (empuxo do lado contido menos o repouso K0 = 1 − sen φ' "
         'de solo normalmente adensado do lado escavado; diferença negativa tomada como nula) e molas limitadas '
         'pelo passivo menos o repouso, sem alívio do lado contido; nas fases com apoios a ficha não é '
         'recalculada por equilíbrio-limite (passivo mobilizado ≤ disponível/Fp).',
    # item 8.35 (P5): molas de Winkler e status do deslocamento (frase condicional; esta é a do padrão)
    147: "molas de Winkler do deslocamento pelo φ' (Terzaghi/Meyerhof), também com c' > 0; φ' = 0: kh = "
         '67·su/D (Davisson); argila mole só por escolha ou su < 25 kPa; nh/kh informado por camada tem '
         'prioridade; deslocamento acima de 3 vezes o limite "Não atende (ELS — deslocamento)" (decisão do '
         'engenheiro).',
    # item 8.33 (P3): Tabela 4 completa da NBR 6122:2022 e notas a, b, c
    145: 'classe mínima do concreto, γc, armadura mínima e comprimento útil armado da estaca pela '
         'Tabela 4 completa da NBR 6122:2022 (tipo de estaca e CAA; γc de cálculo o maior entre o da '
         'tabela e o dos materiais); armadura máxima nas emendas de 8 % até 310 mm e de 6 % a partir '
         'de 310 mm de diâmetro (entre 310 e 400 mm a norma não diz: adotado o mais restritivo) e, '
         'acima de 6 %, só o aço resiste; em Strauss e Franki o diâmetro informado é tomado como o '
         'externo do revestimento; comprimento armado necessário acima do limite de introdução da '
         'armadura (Critérios) só dá aviso.',
    # item 8.30: ductilidade da estaca pelos domínios do ELU (decisão do engenheiro)
    139: 'ductilidade da estaca verificada pelos domínios de deformação do ELU (a barra mais '
         'tracionada tem de escoar, εs ≥ εyd; domínio 4 não atende), sem o limite x/d ≤ 0,45 de vigas '
         'e lajes, por decisão do engenheiro; γc da tabela de estacas mantido; sugestão do '
         'pré-dimensionamento limitada a ρ ≤ 2 % (prática; decisão do engenheiro) — editável.',
    # item 8.30: espaçamento livre mínimo de execução da estaca (hipótese conservadora)
    140: 'espaçamento livre mínimo entre as barras longitudinais da estaca de 100 mm (concretagem '
         'sem vibração ou sob fluido; EN 1536, 7.5.2, FHWA GEC 10 e ACI 336.3R — a conferir), o '
         'maior com a regra de pilar da NBR 6118.',
    # item 8.30: o mesmo mínimo entre as voltas da espiral (hipótese conservadora)
    142: 'espaçamento livre entre as voltas da espiral (passo − Ø da espiral) de pelo menos 100 mm, '
         'o mesmo das barras longitudinais (concretagem sem vibração ou sob fluido; EN 1536, 7.5.2, '
         'e FHWA GEC 10 — a conferir).',
    # item 8.38 (P7.5): viga de coroamento da cortina travada no topo (hipótese conservadora)
    154: 'viga de coroamento da cortina travada no topo: apoio na altura da viga (profundidade até a '
         'face inferior da viga) carrega a viga com a reação de cálculo por metro, a maior das fases '
         'em módulo; flexão horizontal como viga contínua de vãos iguais entre as estacas armadas '
         '(vão entre eixos, sem redistribuição), resistida só pelas barras de canto e pela pele da '
         'face; cortante com os dois ramos horizontais do estribo.',
}
# hipóteses de critério/escopo, que não são "a favor da segurança" (91: o modelo pode ficar contra
# a segurança fora das suas condições — não se diz conservadora)
NAO_CONSERVADORAS = {11, 62, 64, 68, 80, 81, 82, 83, 91, 100, 105, 111, 138, 139, 155}

_TIPO = {'ESPACADA': 'ESPACADA — estacas espaçadas (vão livre entre estacas)',
         'JUSTAPOSTA': 'JUSTAPOSTA — estacas tangentes',
         'SECANTE': 'SECANTE — primárias sem armadura cortadas pelas secundárias armadas'}
_METODO_FICHA = {'maior': 'a maior entre o método completo e Blum simplificado',
                 'completo': 'método completo (Blum simplificado só informativo)',
                 'blum': 'Blum simplificado'}
_NOME_METODO = {'completo': 'Método completo', 'blum': 'Blum simplificado'}
# item 8.29 (D-138): rótulo dos padrões revistos e referência da regra "conservadora"
PADRAO_EC7 = 'padrão, alinhado ao EC7/GEO5'
_AGUA = {'fundo': 'água do lado escavado no fundo de cálculo (escavação drenada)',
         'seco': 'lado escavado sem água (cenário-limite)',
         'informado': 'NA do lado escavado como informado', 'sem': 'sem água do lado escavado'}

# ---------------------------------------------------------------- limpeza própria da cortina
# referências internas que só aparecem nos textos da cortina: "D-99 hip. 1", "D-89 hip. 8h",
# "item 8.10a", "item 8.7 refeito", "— item 8.6." (o `limpar` do muro fica intacto)
_HIP = re.compile(r'(D-\d{1,3})\s+hip(?:ótese|\.)\s*\d+[a-z]?(?:\s*(?:,|e)\s*\d+[a-z]?)*')
_ESPEC = re.compile(r'MELHORIAS_CORTINAS(?:\s+P\d+(?:\.\d+)?(?:\s*"[^"]*")?'
                    r'(?:\s*(?:,|/|\be\b)\s*P\d+(?:\.\d+)?)*)?')
_P_REF = r'P\d+\.\d+(?:\s*(?:,|/|\be\b)\s*P?\d+\.\d+)*'
_P_SO = re.compile(r'\s*\(\s*' + _P_REF + r'\s*\)')              # "(P6.3)"
_P_INICIO = re.compile(r'\(\s*' + _P_REF + r'\s*[;,]\s*')          # "(P6.3; CIRIA …)"
_P_FIM = re.compile(r'\s*[;,]\s*' + _P_REF + r'\s*(?=\))')         # "(… ; P2.5)"
_ITEM_SOLTO = re.compile(r'\s*[—–,;]?\s*\(?\bite(?:m|ns)\s+\d{1,2}\.\d{1,2}[a-c]?\)?(?![\d.]\d)')


def limpar(texto) -> str:
    bruto = str(texto)
    # só o texto que COMEÇAVA pelo número da dúvida ("D-67: ...", "D-69 (...) (...); ...") tem a
    # pontuação/os parênteses iniciais arrumados; "(a) balanço", "— texto" ficam como estão
    comeca_d = bool(re.match(r'\s*D-\d', bruto))
    s = _HIP.sub(r'\1', bruto)
    s = re.sub(r'\bitem 8\.7 refeito', 'esforços refeitos', s)
    s = re.sub(r'[;,]?\s*hipóteses\s+(?=D-\d)', ' ', s)
    # nota de desenvolvimento das hipóteses do 8.10a e decimais com ponto vindos do cálculo
    s = re.sub(r'\s*Decisão do engenheiro em \d{4}-\d{2}-\d{2}\.?', '', s)
    s = re.sub(r'(?<![\d.,])(\d+)\.(\d+)(?=\s*m\b)', r'\1,\2', s)
    s = M.limpar(s)
    s = _ITEM_SOLTO.sub('', s)
    # item 8.37d (revisão do 8.37c): os itens da especificação interna ("(P6.3)", "Sugestão (P6.5)",
    # "(P2.2/P2.6; …)") saem do texto impresso como o D-nn; "P0" (pré-carga) não tem ponto e fica
    s = _P_SO.sub('', s)
    s = _P_INICIO.sub('(', s)
    s = _P_FIM.sub('', s)
    if 'MELHORIAS_CORTINAS' in s:
        # "ver MELHORIAS…" não deixa o "ver" solto (revisão do 8.37c)
        s = re.sub(r'\b[Vv]er\s+(?=MELHORIAS_CORTINAS)', '', s)
        # revisão 1 do 8.37c: o nome da especificação interna sai do texto impresso, como o D-nn e o
        # "item 8.x" (regra do 8.23); a pontuação que sobrar em volta é arrumada
        s = _ESPEC.sub('', s)
        s = re.sub(r'\(\s*[;,—–]?\s*\)', '', s)
        s = re.sub(r'\s*[;,—–]\s*(?=\))', '', s)
        s = re.sub(r'(?<=\()\s*[;,—–]\s*', '', s)
        s = re.sub(r'^\s*[:;,—–]\s*', '', s)
        s = re.sub(r'\s*[;,—–]\s*$', '', s)
    # sinais ASCII das fontes do cálculo → os da memória
    s = s.replace('>=', '≥').replace('<=', '≤')
    s = re.sub(r'\(\s*\)', '', s)
    if comeca_d and s.startswith('('):
        s = re.sub(r'^\(([^()]*(?:\([^()]*\)[^()]*)*)\)', r'\1', s)
        s = re.sub(r'\)\s+\(([^()]*)\)', r'); \1', s)
    if comeca_d:
        s = re.sub(r'^[\s:;,.—–]+', '', s)
    s = re.sub(r'\s+([.,;:])', r'\1', s)
    s = re.sub(r'\s{2,}', ' ', s)
    return s.strip()


def _limpar_tudo(obj, refs: set):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'tipo':
                continue
            if isinstance(v, str):
                refs |= M.duvidas_citadas(v)
                obj[k] = limpar(v)
            else:
                _limpar_tudo(v, refs)
    elif isinstance(obj, list):
        for j, v in enumerate(obj):
            if isinstance(v, str):
                refs |= M.duvidas_citadas(v)
                obj[j] = limpar(v)
            else:
                _limpar_tudo(v, refs)


# hipóteses de critério do trecho: entram SEMPRE na lista "a confirmar" (mesmo sem check que as
# cite) e com os valores do trecho (`frase_criterio`)
CRITERIO = (65, 66, 68, 69, 75, 76, 77, 79)


def _fracao_H(lim) -> str:
    """Limite de deslocamento como "H/150" quando 1/lim é inteiro (como na verificação); senão "0,0067·H"."""
    k = 1. / lim if lim > 0 else 0.
    return f'H/{round(k)}' if k and abs(k - round(k)) < 1e-6 * k else f'{n(lim, 4)}·H'


def _rotulo_criterio(cc, k) -> str:
    """Rótulo do valor do critério k (item 8.29, D-138): igual ao padrão atual → "padrão" (ou
    "padrão, alinhado ao EC7/GEO5" em Fp e MEFP; "padrão; decisão do engenheiro" no método e no
    vão; "padrão; proposta aceita pelo engenheiro" no EI); igual ao padrão anterior ao 8.29 →
    "padrão anterior"; senão "valor editado em Critérios"."""
    pad, ant = P.new_criteria_cortina(), P.CRITERIOS_CORTINA_PADROES_ANTIGOS

    def igual(a, b):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
            return abs(float(a) - float(b)) < 1e-9
        return a == b
    if igual(cc[k], pad[k]):
        if k in P.CRITERIOS_CORTINA_ALINHADOS_EC7:
            return PADRAO_EC7
        return P.ROTULOS_PADRAO_CORTINA.get(k, 'padrão')
    if k in ant and igual(cc[k], ant[k]):
        return 'padrão anterior'
    # item 8.37e (D-155): padrões revistos em 2026-10-29 — o valor de antes é o "padrão anterior"
    a837 = P.CRITERIOS_CORTINA_ANTES_837E
    if k in a837 and cc.get(k) is not None and igual(cc[k], a837[k]):
        return 'padrão anterior'
    if k == 'origem_Mk_Vk' and cc[k] == P.ORIGEM_MK_VK_ANTERIOR:
        return 'padrão anterior'          # item 8.34 (D-146): 'A' foi o padrão até o 8.33
    return 'valor editado em Critérios'


def frase_deslocamento_apoios(seg):
    """Frase da hipótese 77 quando a fase mostrada tem apoios (item 8.37b, revisão 2; D-153)."""
    cc = seg['criteria']['cortina']
    lim, ei = cc['desloc_limite'], cc['EI_fator']
    ng = ('; acima de 3 vezes o limite rebaixado a aviso: "deslocamento não governa" (decisão do '
          'engenheiro em Critérios)' if cc.get('deslocamento_nao_governa') else
          '; acima de 3 vezes o limite "Não atende (ELS — deslocamento)"')
    return (f"deslocamento máximo da estaca estimado pela viga sobre molas com apoios (δ = máx|y| ao "
            f"longo da estaca, combinação frequente), com EI = {n(ei)}·Ecs·Ic; limite {_fracao_H(lim)} "
            f"como aviso até 3 vezes o limite{ng}."), True


def frase_criterio(d, seg):
    """(texto, conservadora) da hipótese de critério d com os valores do trecho; None se d não é de
    critério. Rótulo do valor por `_rotulo` (padrão / padrão alinhado ao EC7/GEO5 / padrão anterior /
    valor editado). Item 8.29 (D-138): os padrões revistos (método completo, Fp 1,5, MEFP desligada,
    vão 0,3·D, EI 0,7) deixaram de ser os mais severos — a frase só se diz conservadora com valor
    igual ou mais severo que o padrão ANTERIOR (`CRITERIOS_CORTINA_PADROES_ANTIGOS`)."""
    cc = seg['criteria']['cortina']
    pad = P.new_criteria_cortina()
    ant = P.CRITERIOS_CORTINA_PADROES_ANTIGOS

    def ed(k):
        return _rotulo_criterio(cc, k)
    if d == 65:
        if cc['metodo_ficha'] == 'maior':
            return ('ficha calculada pelo método completo (equilíbrio de forças e de momentos com a '
                    'inversão das pressões abaixo do ponto de rotação) e por Blum simplificado; adotada '
                    f"a maior das duas ({ed('metodo_ficha')}; editável em Critérios)."), True
        if cc['metodo_ficha'] == 'completo':
            return ('ficha pelo método completo (equilíbrio de forças e de momentos com a inversão das '
                    f"pressões abaixo do ponto de rotação; {ed('metodo_ficha')}); Blum simplificado "
                    'calculado só como informativo, sem governar (editável em Critérios).'), False
        return ('ficha só por Blum simplificado, escolhido em Critérios (o padrão adota o método '
                'completo).'), False
    if d == 66:
        if cc['seguranca'] == P.SEGURANCA_EC7:
            return ("segurança da ficha pela opção EC7 DA1-C2: tg φ' e c' ÷ 1,25, q × 1,3, Fp = 1, δ do passivo de φd (EN 1997-1:2004, "
                    f"Anexo A; fatores fixos, escolha em Critérios); Mk e Vk característicos, Md e Vd = máx(γf·valor característico; valor de C2, sem γf); em fase com apoios, exigido Fp = {n(cc['Fp'])} "
                    'dos Critérios sobre o passivo característico (hipótese conservadora), e os esforços são os da viga com apoios, sem C2 (decisão do engenheiro).'), False
        if cc['seguranca'] == 'Fp':
            v = cc['Fp']
            return (f"segurança da ficha por fator sobre o empuxo passivo, Fp = {n(v)} ({ed('Fp')}; "
                    'faixa usual 1,5 a 2,0 — Padfield & Mair, CIRIA 104; valor da literatura, não '
                    'normativo, editável).'), v >= ant['Fp'] - 1e-9
        v = cc['gamma_ficha']
        return (f"segurança da ficha por γ = {n(v)} sobre a ficha do equilíbrio com Fp = 1 "
                f"({ed('gamma_ficha')}; acréscimo usual de 20 % a 40 % — Das; Bowles; não normativo, "
                'editável).'), v >= pad['gamma_ficha'] - 1e-9
    if d == 68:
        if seg['cortina']['tipo'] != 'ESPACADA':
            return None
        if cc.get('passivo_3d', 'weissenbach') == 'weissenbach':
            return ('decisão do engenheiro: nas estacas espaçadas, empuxo ativo e água na largura s e '
                    'empuxo passivo na largura efetiva de Weißenbach (EAB), limitada a s — expressão '
                    'transcrita de fontes secundárias, a conferir no original.'), False
        return ('estacas espaçadas: empuxo ativo e água na largura s; empuxo passivo só na largura D, '
                'sem ganho tridimensional.'), True
    if d == 69:
        # vão livre aceito sem vedação (Critérios): só a ESPACADA tem vão entre estacas
        if seg['cortina']['tipo'] != 'ESPACADA':
            return None
        ved = ('; a vedação de concreto projetado, quando houver, é dimensionada sob a pressão ativa '
               'plena, sem redução por arqueamento.')
        if P.vao_livre_relativo(cc):
            # relativo (D-138): fração de D — padrão 0,3·D, decisão do engenheiro, sem valor normativo
            fr, D = float(cc['vao_livre_fracao_D']), float(seg['cortina']['D'])
            return (f"sem vedação, vão livre entre estacas de até {n(fr)}·D = {n(fr * D)} m aceito por "
                    f"arqueamento ({ed('vao_livre_fracao_D')}; decisão do engenheiro, sem valor "
                    'normativo)' + ved), False
        v = float(cc['vao_livre_sem_vedacao'])
        if v <= 1e-9:
            return ('sem vedação, nenhum vão livre entre estacas é aceito por arqueamento '
                    f"({ed('vao_livre_sem_vedacao')}, editável em Critérios)" + ved), True
        return (f"sem vedação, vão livre entre estacas de até {n(v)} m aceito por arqueamento "
                "(valor editado em Critérios; sem valor normativo)" + ved), False
    if d == 75:
        v = cc['fs_hidraulica']
        return (f"água hidrostática dos dois lados, sem perda de carga por percolação (maior pressão "
                f"líquida); ruptura hidráulica de fundo com FS mínimo de {n(v)} ({ed('fs_hidraulica')}, "
                'editável; sem valor normativo).'), v >= pad['fs_hidraulica'] - 1e-9
    if d == 76:
        # conservadora só com as duas ligadas (o padrão anterior ao 8.29); MEFP desligada é o padrão
        # novo (alinhado ao EC7/GEO5, D-138) — frase neutra, sem contradizer o critério efetivo
        # item 8.32 (D-144): 'se_coesivo' (literal) = True do padrão anterior (camadas com c' > 0):
        # conservadora com a sobreescavação ligada
        ok = bool(cc['sobreescavacao']) and cc['mefp'] in (True, 'se_coesivo')
        partes = [(f"sobreescavação não prevista de {n(cc['sobreescavacao_fracao'] * 100, 0)} % de H "
                   f"(até {n(cc['sobreescavacao_max'])} m) somada à escavação (EN 1997-1, 9.3.2.2; "
                   'CIRIA C580)' if cc['sobreescavacao']
                   else f"sobreescavação não prevista desligada ({ed('sobreescavacao')})"),
                  'pressão mínima de fluido equivalente ' + _mefp_txt(seg)]
        return '; '.join(partes) + '; editável em Critérios.', ok
    if d == 77:
        lim, ei = cc['desloc_limite'], cc['EI_fator']
        ng = ('; acima de 3 vezes o limite rebaixado a aviso: "deslocamento não governa" (decisão '
              'do engenheiro em Critérios)' if cc.get('deslocamento_nao_governa') else
              '; acima de 3 vezes o limite "Não atende (ELS — deslocamento)"')
        so_b = cc.get('deslocamento_metodo', 'viga_molas') == 'viga_molas'
        met = ("pela viga sobre apoio elástico (o balanço engastado no ponto de rotação fica "
               f"informativo; {_rotulo_criterio(cc, 'deslocamento_metodo')})" if so_b else
               '(balanço engastado no ponto de rotação e viga sobre apoio elástico), o maior dos dois '
               f"({_rotulo_criterio(cc, 'deslocamento_metodo')})")
        # item 8.37e (D-155): só a viga sobre molas é menos severa que o máx(a; b) de antes
        return (f"deslocamento do topo estimado {met}, com EI = {n(ei)}·Ecs·Ic ({ed('EI_fator')}); "
                f"limite {_fracao_H(lim)} ({ed('desloc_limite')}) como aviso até 3 vezes o limite"
                f"{ng}."), \
            ei <= ant['EI_fator'] + 1e-9 and not so_b
    if d == 79:
        # item 8.37e (D-155): Coulomb δ = φ'/3 é o padrão novo (decisão do engenheiro); só Rankine
        # (δ = 0, o padrão anterior) é conservador
        rot = _rotulo_criterio(cc, 'delta_passivo')
        if cc['delta_passivo'] == 'rankine':
            return f"empuxo passivo por Rankine (δ = 0) ({rot}).", True
        return f"empuxo passivo por Coulomb com δ limitado a φ'/3 ({rot}).", False
    return None


# hipóteses que dependem de uma escolha do trecho (Critérios, provisória, cobrimento): só entram
# se citadas pelos checks, mas com o texto do que o cálculo fez com aquela escolha
CONDICIONAIS = (29, 67, 70, 71, 74, 85, 86, 87, 88, 90, 94, 97, 138, 139, 140, 142, 144, 146, 147, 152)


def _coesao_ativo_usada(seg) -> bool:
    """O c' entra no ativo só com `coesao_ativo` e alguma camada com c' > 0 (`cortina.fenda.coesao_no_ativo`)."""
    from estructo.fundacoes.cortinas.motor.cortina.fenda import coesao_no_ativo
    return coesao_no_ativo(seg)


def _z_fenda_txt(seg) -> str:
    """Água nas fendas de tração pelos critérios `z_fenda_max` (item 8.32, P1; D-144), com o valor, e `agua_fenda_camadas` (item 8.41d)."""
    cc = seg['criteria']['cortina']
    base = _z_fenda_base(seg)
    if cc.get('z_fenda_max', 'ate_H') == 'sem_agua':
        return base
    if cc.get('agua_fenda_camadas', 'nao_drenadas') == 'todas':
        return f"em todas as camadas, inclusive as com φ' > 0 (fora do padrão, que só admite água em φ' = 0), {base}"
    resto = 'vale a pressão mínima' if _mefp_efetiva(seg) else 'sem pressão mínima, empuxo ativo nulo na zona de tração'
    return (f"em camada com φ' > 0, sem água na fenda ({_rotulo_criterio(cc, 'agua_fenda_camadas')}), {resto}; "
            f"em camada com φ' = 0, {base}")


def _z_fenda_base(seg) -> str:
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    cc, H = seg['criteria']['cortina'], seg['cortina']['H']
    dH = PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'], cc['sobreescavacao_max'])
    modo = cc.get('z_fenda_max', 'ate_H')
    rot = _rotulo_criterio(cc, 'z_fenda_max')
    if modo == 'ate_zc':
        return f"fendas cheias d'água em toda a zona de tração, até z_c ({rot})"
    if modo == 'ate_H':
        return (f"fendas cheias d'água até o fundo de cálculo, z_fenda_max = mín(z_c; H + ΔH) com "
                f"H + ΔH = {n(H + dH)} m ({rot}), sem água de fenda abaixo")
    if modo == 'valor':
        return (f"fendas cheias d'água até z_fenda_max = {n(cc['z_fenda_max_valor'])} m ({rot}), sem "
                'água de fenda abaixo')
    return f"fendas de tração sem água ({rot}; vale só o NA informado)"


def _mefp_efetiva(seg) -> bool:
    """MEFP aplicada no trecho (`pressoes.pressoes`, D-144): True nas camadas com c' > 0;
    'se_coesivo' também (leitura literal da decisão do engenheiro), com ou sem c' no ativo."""
    m = seg['criteria']['cortina']['mefp']
    so = seg['soil']
    return (m is True or m in ('se_coesivo', P.MEFP_SIGMA)) and any(
        (k.get('c') or 0.) > 0 for k in (so.get('layers') or [so]))


def _mefp_txt(seg) -> str:
    """Texto do critério `mefp` (True / False / 'se_coesivo'; D-76, D-143 q.3, D-144)."""
    cc = seg['criteria']['cortina']
    m, k = cc['mefp'], nu(cc['mefp_gamma'], 'gradiente', 1)
    rot = _rotulo_criterio(cc, 'mefp')
    env = f"σa + u_fenda ≥ k_min·z com k_min = {k} (gradiente absoluto, CIRIA C580)"
    if m is False:
        return f'desligada: empuxo ativo só sem tração, σa ≥ 0 ({rot})'
    if m == P.MEFP_SIGMA:
        return "mínimo 0,20·σz nas camadas com c' > 0, com σz efetivo e sem a sobrecarga (opção de Critérios, D-172)"
    if _mefp_efetiva(seg):
        return f"ligada nas camadas com c' > 0: {env} ({rot})"
    return (f"ligada nas camadas com c' > 0 ({rot}); neste trecho não há camada com c' > 0: empuxo "
            'ativo só sem tração, σa ≥ 0')


def frase_condicional(d, seg):
    """(texto, conservadora) da hipótese d conforme as escolhas do trecho; None = não se aplica ao
    trecho (sai da lista). Lança KeyError se d não é condicional."""
    cc = seg['criteria']['cortina']
    pad = P.new_criteria_cortina()
    fp = cc['seguranca'] == 'Fp'
    sob = bool(cc['sobreescavacao'])
    if d == 29:
        txt = HIPOTESES_CORTINA[29]
        if _coesao_ativo_usada(seg):
            txt = txt[:-1] + f"; zonas de tração do ativo: {_z_fenda_txt(seg)}."
            # item 8.32 (D-144): só a fenda cheia até z_c em todas as camadas (o anterior) se diz conservadora
            return txt, cc.get('z_fenda_max', 'ate_H') == 'ate_zc' and cc.get('agua_fenda_camadas', 'nao_drenadas') == 'todas'
        return txt, True
    if d == 144:
        # item 8.32 (P1; D-144): só com c' no ativo; neutra (padrões por decisão do engenheiro)
        if not _coesao_ativo_usada(seg):
            return None
        return (f"fendas de tração com c' no empuxo ativo: {_z_fenda_txt(seg)}; "
                f"pressão mínima de fluido equivalente {_mefp_txt(seg)}; ficha e momento comparados com "
                "o caso c' = 0 no ativo, sem água na fenda (aviso, sem reprovar, quando a hipótese de "
                'fenda dá momento maior).'), False
    if d in (67, 146):
        # item 8.34 (P4; D-146): a frase segue a origem de Mk/Vk efetiva do trecho — uma só frase: a
        # opção A sai pela D-67, B e C pela D-146 (a outra dúvida citada não repete)
        op = cc.get('origem_Mk_Vk', 'A')
        rot = _rotulo_criterio(cc, 'origem_Mk_Vk')
        if (d == 67) != (op == 'A'):
            return None
        if op == 'B':
            return ('Hipótese adotada para os esforços (opção B, ' + rot + '): momento e cortante característicos '
                    'do equilíbrio-limite com o passivo pleno (Fp = 1); a viga sobre molas só informa; a ficha '
                    'continua com o fator de segurança; Md = γf·Mk.'), False
        if op == 'C':
            return ('Hipótese adotada para os esforços (opção C, ' + rot + '): ações (empuxo de terra '
                    'com a sobrecarga e água) × γf e passivo pleno, pelo equilíbrio-limite, como no EC7 '
                    'DA1-C1; Md e Vd saem fatorados, sem novo γf.'), False
        if fp:
            return 'Hipótese adotada para os esforços (opção A, ' + rot + '): ' + HIPOTESES_CORTINA[67], True
        return ('Hipótese adotada para os esforços (opção A, ' + rot + '): momentos e cortantes '
                'característicos do equilíbrio com o passivo pleno (Fp = 1; segurança da ficha '
                + ('pela opção EC7 DA1-C2' if cc['seguranca'] == P.SEGURANCA_EC7 else 'por γ')
                + ', escolhida em Critérios) e a ficha adotada; Md = γf·Mk.'), False
    if d in (70, 85, 97) and seg['cortina']['tipo'] != 'SECANTE':
        return None                   # frases só das secantes
    if d in (85, 97):
        return HIPOTESES_CORTINA[d], d not in NAO_CONSERVADORAS
    if d == 70:
        tol = float(cc['tolerancia_verticalidade'])
        ed = 'padrão' if abs(tol - pad['tolerancia_verticalidade']) < 1e-9 else 'valor editado em Critérios'
        return ('secantes: estacas primárias (sem armadura) fora da resistência e da rigidez; '
                f'sobreposição no pé reduzida pela tolerância de verticalidade de {n(tol * 100, 1)} % '
                f'({ed}).'), tol >= pad['tolerancia_verticalidade'] - 1e-9
    if d == 71:
        cob = float(seg['cortina']['armadura']['cobrimento'])
        # item 8.37e (D-155): 45 mm ou o mínimo da CAA (elevado automaticamente) = padrão
        cmin = P.cobrimento_min_estaca(seg['materials']['exposure_class'])
        ed = ('padrão' if abs(cob - P.CORTINA_COVER_PADRAO) < 1e-9 else
              'padrão elevado ao mínimo da CAA' if abs(cob - max(P.CORTINA_COVER_PADRAO, cmin)) < 1e-9
              else 'valor informado')
        # item 8.37e (D-155): padrão 45 mm por decisão do engenheiro; conservadora só com o valor
        # anterior (75 mm) ou maior
        return ('classe do concreto e γc da estaca pelo tipo de estaca e pela CAA (NBR 6122:2022, '
                '8.6.3 e Tabela 4), aplicados também à flexão e ao '
                f'cortante; cobrimento da estaca de {n(cob * 1e3, 0)} mm ({ed}).'), \
            cob >= P.CORTINA_COVER_PADRAO_ANTERIOR - 1e-9
    if d == 74:
        if seg['cortina'].get('provisoria'):
            return ('cortina provisória (padrão desde a decisão do engenheiro de 2026-10-29; escolha do '
                    'trecho): abertura de fissuras (ELS-W) não verificada; as demais verificações '
                    'valem.'), False
        return HIPOTESES_CORTINA[74], True
    if d == 86:
        partes = ['perfil de camadas com a última camada prolongada até o pé']
        if _coesao_ativo_usada(seg):
            forma = ("σa = Ka·σ'v − 2c'·√Ka" if seg['criteria']['method'] == 'Rankine' else "σa = Ka·cos δ·σ'v − 2c'·cos φ'·cos δ/(1 + sen(φ' + δ))")
            partes.append(f"c' considerado no empuxo ativo ({forma}, sem tração; padrão por decisão do engenheiro, "
                          f"desligável em Critérios)")
            partes.append(f"zonas de tração: {_z_fenda_txt(seg)}")
        elif cc.get('coesao_ativo'):
            partes.append("nenhuma camada com c' > 0: sem coesão no empuxo ativo")
        else:
            partes.append('coesão desprezada no empuxo ativo (escolha em Critérios)')
        # D-163: desprezar c' não tem sentido fixo (com fenda profunda e água, dá empuxo menor): a marca fica só no Fp
        partes.append('Fp aplicado também à coesão do passivo (a favor da segurança)' if fp else
                      "c' do passivo ÷ 1,25 na ficha (EC7 DA1-C2); integral nos esforços" if cc['seguranca'] == P.SEGURANCA_EC7 else
                      'coesão do passivo integral (Fp = 1; segurança da ficha por γ)')
        return '; '.join(partes) + '.', False
    if d == 87:
        partes = [('ficha medida do fundo de projeto, com o equilíbrio no fundo de cálculo (com a '
                   'sobreescavação)') if sob else
                  ('ficha medida do fundo da escavação (sobreescavação desligada; '
                   f"{_rotulo_criterio(cc, 'sobreescavacao')})")]
        if fp:
            partes.append('passivo do lado contido abaixo do ponto de rotação também reduzido por Fp')
        partes.append('inversão linear das pressões abaixo do ponto de rotação')
        return '; '.join(partes) + '.', sob and fp
    if d == 88:
        base = ('Blum: acréscimo de 20 % medido a partir do fundo de projeto (inclui a sobreescavação)'
                if sob else 'Blum: acréscimo de 20 % medido a partir do fundo da escavação')
        if cc['metodo_ficha'] == 'completo':
            # D-138: Blum só informativo — a contraforça é mostrada, sem reprovar
            return (base + '; Blum só informativo (a ficha é a do método completo): a contraforça '
                    'concentrada é mostrada, sem reprovar.'), False
        return (base + '; a contraforça concentrada é verificada contra a contrapressão disponível e '
                'reprova se não for mobilizada.'), True
    if d == 90:
        gf = 'γf único, o maior entre os do empuxo, da sobrecarga e da água presentes.'
        if cc['metodo_ficha'] == 'maior':
            return 'esforços pela envoltória dos dois métodos da ficha e dos cenários de água; ' + gf, True
        if cc['metodo_ficha'] == 'completo':
            return (f"esforços do método completo da ficha ({_rotulo_criterio(cc, 'metodo_ficha')}; Blum só "
                    'informativo, fora da envoltória), com a envoltória dos cenários de água; ' + gf), False
        return ('esforços do método da ficha escolhido em Critérios (Blum simplificado), com a '
                'envoltória dos cenários de água; ' + gf), False
    if d == 138:
        return None                   # 8.29: valores efetivos já nas frases de critério (sem repetir)
    if d == 139:
        # item 8.30 (D-139): ductilidade pelo domínio e ρ máximo da SUGESTÃO, com o valor do trecho
        rho = float(cc.get('rho_max_sugestao', P.RHO_MAX_SUGESTAO_PADRAO))
        rot = ('prática; decisão do engenheiro' if abs(rho - P.RHO_MAX_SUGESTAO_PADRAO) < 1e-9
               else 'valor editado em Critérios')
        phi = float(cc.get('phi_max_sugestao', P.PHI_MAX_SUGESTAO_PADRAO))
        rot_phi = ('decisão do engenheiro' if abs(phi - P.PHI_MAX_SUGESTAO_PADRAO) < 1e-9
                   else 'valor editado em Critérios')
        return ('ductilidade da estaca verificada pelos domínios de deformação do ELU (a barra mais '
                'tracionada tem de escoar, εs ≥ εyd; domínio 4 não atende), sem o limite x/d ≤ 0,45 '
                'de vigas e lajes, por decisão do engenheiro; γc da tabela de estacas mantido; '
                f'sugestão do pré-dimensionamento limitada a ρ ≤ {n(rho * 100, 1)} % ({rot}) — '
                'editável em Critérios; a verificação mantém o máximo normativo de 4 % (8 % nas '
                f'emendas); sugestão limitada a Ø ≤ {n(phi, 1).replace(",0", "")} mm ({rot_phi}) — '
                'editável.'), False
    if d == 142:
        # item 8.30 (D-142): mínimo entre voltas da espiral = o critério das barras (D-140)
        s = float(cc.get('espacamento_livre_min_estaca', P.ESPACAMENTO_LIVRE_ESTACA_PADRAO) or 0.)
        if s <= 1e-9:
            return None               # critério desligado: sem a regra (a frase 140 já diz)
        rot = ('padrão' if abs(s - P.ESPACAMENTO_LIVRE_ESTACA_PADRAO) < 1e-9
               else 'valor editado em Critérios')
        return (f'espaçamento livre entre as voltas da espiral (passo − Ø da espiral) de pelo menos '
                f'{n(s * 1e3, 0)} mm ({rot}), o mesmo das barras longitudinais (concretagem sem '
                'vibração ou sob fluido; EN 1536, 7.5.2, e FHWA GEC 10 — a conferir).'), True
    if d == 140:
        # item 8.30 (D-140): mínimo de execução da estaca; conservadora com o padrão ou maior
        s = float(cc.get('espacamento_livre_min_estaca', P.ESPACAMENTO_LIVRE_ESTACA_PADRAO) or 0.)
        pad_s = P.ESPACAMENTO_LIVRE_ESTACA_PADRAO
        if s <= 1e-9:                 # None ou 0 = desligado em Critérios
            return ('espaçamento livre entre as barras da estaca só pela regra de pilar da NBR 6118 '
                    '(mínimo de execução zerado em Critérios; concretagem sem vibração ou sob fluido '
                    'pede 100 mm pela EN 1536, 7.5.2 — a conferir).'), False
        # item 8.37e (D-155): padrão 70 mm por decisão do engenheiro; conservadora só com o valor
        # anterior (100 mm, EN 1536) ou maior
        rot = _rotulo_criterio(cc, 'espacamento_livre_min_estaca') if abs(s - pad_s) < 1e-9 else (
            'padrão anterior' if abs(s - P.ESPACAMENTO_LIVRE_ESTACA_ANTERIOR) < 1e-9
            else 'valor editado em Critérios')
        return (f'espaçamento livre mínimo entre as barras longitudinais da estaca de '
                f'{n(s * 1e3, 0)} mm ({rot}; concretagem sem vibração ou sob fluido; EN 1536, 7.5.2, '
                'FHWA GEC 10 e ACI 336.3R — a conferir), o maior com a regra de pilar da NBR 6118; '
                'editável em Critérios.'), s >= P.ESPACAMENTO_LIVRE_ESTACA_ANTERIOR - 1e-9
    if d == 147:
        # item 8.35 (P5; D-147): regra da mola em c' > 0 e decisão "deslocamento não governa"
        antiga = cc.get('mola_coesivo', 'phi') == 'argila_mole'
        mola = ("camadas com c' > 0 tratadas como argila mole (nh = 271 kN/m³; regra até o 8.34, escolhida "
                'em Critérios — conservadora)' if antiga else
                "molas de Winkler pelo φ' (Terzaghi/Meyerhof), também com c' > 0 (padrão; decisão do "
                "engenheiro); φ' = 0: kh = 67·su/D (Davisson); argila mole só por escolha ou su < 25 kPa")
        st = ('deslocamento acima de 3 vezes o limite rebaixado a aviso: "deslocamento não governa" (sem '
              'vizinhos/redes; decisão do engenheiro em Critérios)' if cc.get('deslocamento_nao_governa')
              else 'deslocamento acima de 3 vezes o limite "Não atende (ELS — deslocamento)" (decisão do '
                   'engenheiro)')
        return f"{mola}; nh/kh informado por camada tem prioridade; {st}.", antiga
    if d in (94, 152):
        if seg['cortina'].get('provisoria'):
            return None               # provisória: sem verificação de fissuras (frase da hipótese 74)
        # item 8.40b2 (D-160): o b1 de serviço não é limite superior do momento real: não se diz conservador
        return HIPOTESES_CORTINA[d], d == 94
    raise KeyError(d)


def hipoteses_obra(refs, seg=None, com_apoios=False, viga_carregada=False) -> list[str]:
    """Frases de obra das dúvidas citadas; com o trecho, as de critério SEMPRE e as condicionais com
    as escolhas dele. Só frases próprias da cortina: dúvida do muro sem frase de cortina sai.
    `com_apoios` (item 8.37b, revisão 2; D-153): a análise mostrada é de fase com apoios — sem a
    frase 99 (balanço no ponto de rotação) e com a 77 da viga com apoios (não "o maior dos dois").
    `viga_carregada` (item 8.38, P7.5; D-154): a viga de coroamento recebe a reação do apoio no topo —
    a frase 78 ("sem carga calculada") sai."""
    refs = set(refs) | (set(CRITERIO) if seg is not None else set())
    out = []
    for d in sorted(refs):
        if com_apoios and d == 99:
            continue
        if viga_carregada and d == 78:
            continue
        if com_apoios and d == 77 and seg is not None:
            fr = frase_deslocamento_apoios(seg)
        elif seg is not None and d in CRITERIO:
            fr = frase_criterio(d, seg)
        elif seg is not None and d in CONDICIONAIS:
            fr = frase_condicional(d, seg)
        elif d in HIPOTESES_CORTINA:
            fr = HIPOTESES_CORTINA[d], d not in NAO_CONSERVADORAS
        else:
            fr = None
        if fr is not None:
            txt, cons = fr
            txt = _U.texto_fixo(txt)          # item 8.78b: "10 kN/m³", "25 kPa" no sistema dos textos
            out.append((M.PREFIXO_HIPOTESE if cons else M.PREFIXO_NEUTRA) + txt)
    return out


# ---------------------------------------------------------------- formatação
n = M.n
nt, nu, ru = M.nt, M.nu, M.ru          # item 8.78b: números e rótulos no sistema dos textos


def _m(v, casas=2):
    return '—' if v is None else f'{n(v, casas)} m'


def _mm(v_m, casas=1):
    return '—' if v_m is None else f'{n(v_m * 1e3, casas)} mm'


def _barra(d):
    return f"{d['n']} {M._bitola(d['diameter'])}"


def _cota(v):
    return 'não informado' if v is None else f'cota {n(v)} m'


def _estado_secao(cks):
    est = [c['estado'] for c in cks]
    if not est:
        return None
    if all(e == NAO_APLICAVEL for e in est):
        return NAO_APLICAVEL
    return M.pior(est)


def _verifs(cks, tirar=()):
    """Bloco "verificação" de cada check com a memória do próprio check (sem as hipóteses
    comuns, que vão para a lista do trecho)."""
    out = []
    for c in cks:
        linhas = [x for x in (c.get('memoria') or [c['detalhe']]) if x not in tirar]
        if c['detalhe'] not in linhas and c['estado'] != M.ATENDE:
            linhas.append(c['detalhe'])
        nome = c['verificacao']
        estado = c['estado'] + (' (com aviso)' if c.get('aviso') else '')
        out.append(M._verif(nome, estado, linhas or [c['detalhe']], c.get('fonte') or ''))
    return out


def _tabela_checks(cks):
    linhas = []
    for c in cks:
        estado = c['estado'] + (' (com aviso)' if c.get('aviso') else '')
        linhas.append([c['verificacao'], c['detalhe'], estado])
    return M._tab(['Verificação', 'Resultado', 'Estado'], linhas, estado=2, larguras=[.3, .52, .18])


# ---------------------------------------------------------------- análise (só chama a API)


def analisar(project, i) -> dict:
    """`verificacao.analisar_cortina` (nunca levanta para entrada válida) e as pressões por metro do
    cenário de água que governa a ficha."""
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
    r = VC.analisar_cortina(project, i)
    seg = project['segments'][i]
    fi = r['geotecnia']['ficha']
    pc = None
    try:
        z_fim = None
        if fi is not None and fi.eq is not None:
            z_pe = fi.z_pe if fi.z_pe is not None else fi.eq.z_pe
            z_fim = max(z_pe, fi.eq.z_pe) + .01
        # item 8.53f: a ficha e os esforços do trecho usam o NA e a sobrecarga da etapa final
        pc = PR.pressoes_trecho(P.com_etapa_final(seg), z_max=z_fim,
                                agua_escavado=None if fi is None else fi.agua_escavado)
    except Exception:                 # noqa: BLE001 — a memória nunca quebra (o check já diz o erro)
        pc = None
    r['pressoes'] = pc
    return r


# ---------------------------------------------------------------- 1. dados


def _dados(project, i, seg, L, r) -> list:
    c, so, mat = seg['cortina'], seg['soil'], seg['materials']
    g = r['base'].get('geometria') or {}
    tipo = c['tipo']
    D = c['D']
    Dp = c.get('D_primaria') or D
    topo = P.cota_topo_cortina(seg)
    arr = P.cota_arrasamento(seg)
    par = [('Obra', project.get('name') or '—'), ('Trecho', seg['name']),
           ('Comprimento L', f'{n(L)} m'), ('Tipologia', 'CORTINA — cortina de estacas em balanço'),
           ('Tipo', _TIPO.get(tipo, tipo)),
           ('Lado do solo contido', 'esquerda' if seg.get('fill_side') == 'left' else 'direita'),
           ('Diâmetro D' + (' (secundária armada)' if tipo == 'SECANTE' else ''), f'{n(D)} m')]
    if tipo == 'SECANTE':
        par.append(('Diâmetro Dp (primária, sem armadura)', f'{n(Dp)} m'))
    par += [('s informado (eixo a eixo)', f"{n(c['s'], 3)} m"),
            ('s real do trecho (L/nº de vãos)', '—' if not g else f"{n(g['s'], 3)} m"),
            ('Estacas no trecho', '—' if not g else
             f"{g['n']} ({g['n_armadas']} armadas" + (f", {g['n_primarias']} primárias)" if g.get('n_primarias')
                                                        else ')'))]
    if g and tipo == 'ESPACADA':
        par.append(('Vão livre s − D', f"{n(g['vao_livre'], 3)} m"))
    if g and tipo == 'JUSTAPOSTA' and g.get('folga') is not None:
        par.append(('Folga s − D', f"{n(g['folga'], 3)} m"))
    if g and tipo == 'SECANTE' and g.get('sobreposicao') is not None:
        par.append(('Sobreposição e = (D + Dp)/2 − s', f"{n(g['sobreposicao'], 3)} m"))
    par += [('Altura de escavação H', f"{n(c['H'])} m"),
            ('Cotas: fundo da escavação; topo do terreno contido',
             f"{n(seg.get('base_level') or 0.)} m; {n(topo)} m"),
            ('Arrasamento (face inferior da viga)',
             f"cota {n(arr)} m" + (' (automático: topo − h da viga)' if c.get('arrasamento') is None else '')),
            ('Ficha', 'calculada' if c.get('ficha_modo') != 'imposta' else f"imposta: D = {n(c['ficha'])} m"),
            ('Situação', 'provisória (sem verificação de fissuras)' if c.get('provisoria') else 'permanente')]
    b = [M._par(f"Unidades: {_U.ut('forca')}, m, {_U.ut('pressao')}; fck e fyk em MPa. Profundidade z medida do topo do terreno "
                f"contido para baixo. Esforços e pressões da ficha POR ESTACA ARMADA ({_U.ut('momento')}, {_U.ut('forca')} e {_U.ut('forca_m')} "
                'por estaca), com a conversão por metro de cortina indicada onde se aplica.'),
         M._kv(par),
         dict(tipo='figura_cortina', trecho=i, vista='secao'),
         dict(tipo='figura_cortina', trecho=i, vista='planta'),
         M._sub('Solo e cargas'),
         # item 8.53f: com camadas, γ, φ' e c' ficam só na tabela delas
         M._kv(([] if so.get('layers') else [('γ; γsat', f"{nu(so['gamma'], 'peso_especifico', 1)}; " + (nu(so['gamma_sat'], 'peso_especifico', 1)
                                                            if so.get('gamma_sat') is not None else 'não informado')),
                ("φ'; c'", f"{n(so['phi'], 1)}°; {nu(so.get('c') or 0., 'pressao', 1)}")]) + [
                ('δ (atrito solo-estaca)', f"{n(so.get('delta') or 0., 1)}°"),
                ('Terreno contido', 'horizontal (β = 0)'),
                ('Sobrecarga q', nu(so.get('q') or 0., 'pressao', 1)),
                ("NA do lado contido", _cota(c.get('na_contido'))),
                ("NA do lado escavado", _cota(c.get('na_escavado')))])]
    camadas = so.get('layers') or []
    if camadas:
        # item 8.42: até o pé do cálculo; a camada que começa abaixo dele não entra
        fi = r['geotecnia'].get('ficha')
        z_pe = None if fi is None or fi.eq is None else (fi.z_pe if fi.z_pe is not None else fi.eq.z_pe)
        topo_c = P.cota_topo_cortina(seg)

        def _cotas(k, z0):
            ult = k == len(camadas) - 1 or (z_pe is not None and z0 + camadas[k]['thickness'] >= z_pe)
            base = (f"{topo_c - z_pe:+.2f}".replace('.', ',') if z_pe is not None else 'pé') if ult else f"{topo_c - z0 - camadas[k]['thickness']:+.2f}".replace('.', ',')
            return f"{topo_c - z0:+.2f}".replace('.', ',') + ' a ' + base
        linhas, z0 = [], 0.
        for k, x in enumerate(camadas):
            if z_pe is not None and z0 >= z_pe:
                break
            linhas.append([x.get('name') or str(k + 1), _cotas(k, z0), nt(x['gamma'], 'peso_especifico', 1),
                           nt(x.get('gamma_sat'), 'peso_especifico', 1), n(x['phi'], 1), nt(x.get('c', 0.), 'pressao', 1)])
            z0 += x['thickness']
        b.append(M._tab(['Camada', 'Cotas, topo a base (m)', ru('γ (kN/m³)', 'peso_especifico'), ru('γsat (kN/m³)', 'peso_especifico'),
                         "φ' (°)", ru("c' (kPa)", 'pressao')], linhas))
        b.append(M._par('A última camada se prolonga até o pé.'))
    b += M.blocos_sondagem(seg)      # item 8.57
    # item 8.53f: etapas com NA ou sobrecarga próprios, em profundidade a partir do topo
    fs_ = P.fases_trecho(seg) if c.get('fases') else []
    if fs_:     # item 8.56: a sequência executiva, sempre que há fases
        topo_e = P.cota_topo_cortina(seg)
        prof_ = lambda v: 'sem NA' if v is None else n(topo_e - v)
        from estructo.fundacoes.cortinas.motor.cortina import fases_descricao as DE
        de_ = DE.descricoes_fases(seg)
        b.append(M._sub('Sequência executiva'))
        b.append(M._tab(['Etapa', 'Fase', ru('q (kPa)', 'pressao'), 'NA contido, prof. (m)', 'NA escavado, prof. (m)'],
                        [[str(k + 1), de_[k]['texto'], nt(f['_ef']['q'] or 0., 'pressao', 1), prof_(f['_ef']['na_contido']), prof_(f['_ef']['na_escavado'])] for k, f in enumerate(fs_)]))
        b.append(M._par('Os valores acima da tabela são os de partida; cada etapa herda da anterior o que não informa.'))
    a = c['armadura']
    esp = a['espiral']
    prm = ((r['estrutura'].get('elementos') or {}).get('estaca') or {}).get('processo') or {}
    pr = prm.get('parametros') or {}
    b += [M._sub('Materiais e processo executivo'),
          M._kv([('Processo executivo', P.PROCESSOS_CORTINA.get(c.get('processo'), c.get('processo') or '—')),
                 ('Concreto (materiais)', f"fck = {n(mat['fck'], 0)} MPa; γc = {n(mat['gamma_c'])}"),
                 ('Concreto de cálculo da estaca',
                  '—' if not pr else f"fck = {n(pr.get('fck_calc'), 1)} MPa; γc = {n(pr.get('gamma_c_calc'))} "
                                     '(NBR 6122:2022, 8.6.3 e Tabela 4)'),
                 ('Aço', f"fyk = {n(mat['fyk'], 0)} MPa; γs = {n(mat['gamma_s'])}"),
                 ('Classe de agressividade', f"CAA {mat['exposure_class']} (NBR 6118:2026, Tab. 6.1)"),
                 ('Cobrimento da estaca; da viga', f"{n(a['cobrimento'] * 100, 1)} cm; "
                                                   f"{n(P.cobrimento_viga(seg) * 100, 1)} cm")]),
          M._sub('Armaduras informadas'),
          M._tab(['Peça', 'Armadura'],
                 [['Estaca — longitudinal', f"{_barra(a)} distribuídas no perímetro"],
                  ['Estaca — espiral', f"{M._bitola(esp['diameter'])} c/ {n(esp['passo'] * 100, 1)} cm"],
                  ['Estaca — comprimento armado', 'estaca inteira' if a.get('comprimento_armado') is None
                   else f"{n(a['comprimento_armado'])} m"]]
                 + _linhas_viga(c['viga'])
                 + _linhas_vedacao(c), larguras=[.4, .6])]
    return b


def _linhas_viga(v):
    pele = v.get('pele') or {}
    return [['Viga de coroamento — seção', f"b × h = {n(v['b'])} × {n(v['h'])} m"],
            ['Viga — longitudinais (sup.; inf.)', f"{_barra(v['long_sup'])}; {_barra(v['long_inf'])}"],
            ['Viga — pele (por face)', 'sem pele' if not pele.get('n') else _barra(pele)],
            ['Viga — estribos', f"{M._bitola(v['estribo']['diameter'])} c/ {n(v['estribo']['spacing'] * 100, 1)} cm, "
                                + ('4 ramos (dois estribos sobrepostos)' if v['estribo']['ramos'] == 4 else f"{v['estribo']['ramos']} ramos")]]


# ---------------------------------------------------------------- 13a. contribuição da viga de coroamento (item 8.94)
TITULO_VIGA_ALIVIO = 'Contribuição da viga de coroamento'


def blocos_viga_alivio(va) -> list:
    """Item 8.94 (D-224): a rigidez da viga com os números, o alívio da estaca por etapa e os momentos que dimensionam a armadura
    lateral da viga, com a fórmula de cada um (pedido do Eng. Rodrigo: "deixe bem evidente os momentos considerados")."""
    if not va or not va.get('calculada'):
        return [M._aviso(va['mensagem'])] if va and va.get('mensagem') else []
    coef = '5·' if va['vinculo'] == 'biapoiada' else ''
    L, q = va['L'], va['q_d']
    b = [M._sub(TITULO_VIGA_ALIVIO),
         M._par(f"Viga {va['vinculo']} de vão L = {n(L)} m entre cantos/apoios rígidos"
                + (' (comprimento do trecho)' if va.get('L_informado') is None else ' (informado)')
                + f", seção b × h = {n(va['b'])} × {n(va['h'])} m, como mola no topo das estacas, no eixo da viga "
                f"(z = {n(va['z_eixo'])} m), em todas as etapas desde a primeira. Pé da estaca z = {n(va['z_pe'])} m, o da "
                'análise sem a viga.'),
         M._eq([(f"Eci = αE·5600·√fck = {n(va['alpha_E'], 2)}·5600·√{n(va['fck'], 1)} = {n(va['Eci'], 0)} MPa;   "
                 f"Ecs = αi·Eci = {n(va['alpha_i'], 4)}·{n(va['Eci'], 0)} = {n(va['Ecs'], 0)} MPa", 'NBR 6118:2026, 8.2.8'),
                (f"Ib = h·b³/12 = {n(va['h'])}·{n(va['b'])}³/12 = {n(va['Ib'], 5)} m⁴;   EI = fator·Ecs·Ib = "
                 f"{n(va['fator'])}·{n(va['Ecs'], 0)}·10³·{n(va['Ib'], 5)} = {nu(va['EI'], 'EI', 0)}", 'flexão no plano horizontal'),
                (f"K = 384·EI/({coef}L⁴) = 384·{nt(va['EI'], 'EI', 0)}/({coef}{n(L)}⁴) = {nu(va['K'], 'forca_m_m', 1)} por metro de "
                 f"cortina (seção bruta, fator 1,0: {nu(va['K_bruta'], 'forca_m_m', 1)})",
                 'Timoshenko, Strength of Materials, v. 1 (flecha no meio do vão, carga uniforme)')])]
    val = lambda v, g, c=1: '—' if v is None else nt(v, g, c)
    linhas = []
    for x in va['linhas']:
        linhas.append([x['fase'], val(x['Rd_m'], 'forca_m'), val(x['Rd_m_bruta'], 'forca_m'),
                       val(x['Mk_sem'], 'momento_estaca'), val(x['Mk_com'], 'momento_estaca'),
                       '—' if x['alivio'] is None else n(100. * x['alivio'], 1),
                       '—' if x['y_topo_sem'] is None else n(x['y_topo_sem'] * 1e3, 1),
                       '—' if x['y_topo_com'] is None else n(x['y_topo_com'] * 1e3, 1)])
    b += [M._par('Alívio da estaca por etapa (Mk característico por estaca; δ do topo na combinação frequente):'),
          M._tab(['Etapa', ru('Rd viga (kN/m)', 'forca_m'), ru('Rd, EI bruto (kN/m)', 'forca_m'),
                  ru('Mk sem viga (kN·m)', 'momento_estaca'), ru('Mk com viga (kN·m)', 'momento_estaca'), 'Alívio (%)',
                  'δ topo sem (mm)', 'δ topo com (mm)'], linhas,
                 larguras=[.16, .11, .12, .13, .13, .1, .12, .13])]
    if va['vinculo'] == 'biapoiada':
        f_vao = f"M_vão = q_d·L²/8 = {nt(q, 'forca_m', 2)}·{n(L)}²/8 = {nu(va['M_vao'], 'momento', 2)}"
        f_apo = 'M_apoio = 0 (apoio simples)'
    else:
        f_vao = f"M_vão = q_d·L²/24 = {nt(q, 'forca_m', 2)}·{n(L)}²/24 = {nu(va['M_vao'], 'momento', 2)}"
        f_apo = f"M_apoio = q_d·L²/12 = {nt(q, 'forca_m', 2)}·{n(L)}²/12 = {nu(va['M_apoio'], 'momento', 2)}"
    pele = va['pele']
    cs, ci = va['cantos']
    b += [M._par('Momentos considerados no dimensionamento da armadura lateral da viga:'),
          M._eq([(f"q_d = máx|Rd/m| da mola da viga = {nu(q, 'forca_m', 2)} (etapa \"{va['fase_q']}\", EI "
                  f"{'fissurado' if va['rodada_q'] == 'fissurada' else 'bruto'})", 'envoltória das etapas e das duas rigidezes (D-224)'),
                 (f_vao, 'Süssekind, Curso de Análise Estrutural, v. 1'), (f_apo, ''),
                 (f"V_d = q_d·L/2 = {nu(va['V'], 'forca', 2)};   Md = máx(M_vão; M_apoio) = {nu(va['M'], 'momento', 2)}", '')]),
          M._kv([('As,nec por face (seção girada, d_h = ' + n(va['d_h'], 3) + ' m)',
                  '—' if va['As_nec'] is None else f"{n(va['As_nec'] * 1e4)} cm²"),
                 ('As,mín da face (ρmín·b·h)', f"{n(va['As_min'] * 1e4)} cm²"),
                 ('Armadura adotada por face (igual nas duas)',
                  f"1 {M._bitola(cs['diameter'])} + 1 {M._bitola(ci['diameter'])} (cantos)"
                  + (f" + {pele['n']} {M._bitola(pele['diameter'])} (pele)" if pele.get('n') else '')
                  + ('' if va.get('As_face') is None else f" = {n(va['As_face'] * 1e4)} cm²")),
                 ('Pele lateral', ('dimensionada automaticamente' + (f", s = {n(va['s_lateral'] * 100, 1)} cm" if va.get('s_lateral') else ''))
                  if va['lateral_auto'] else 'informada pelo usuário'),
                 ('Estado da viga', va.get('estado') or '—')]),
          dict(tipo='figura_viga_alivio', dados={k: va[k] for k in ('L', 'q_d', 'vinculo', 'M_vao', 'M_apoio', 'V')})]
    b += [M._aviso(a) for a in va.get('avisos') or []]
    return b


def _linhas_vedacao(c):
    if c['tipo'] != 'ESPACADA':
        return []
    ve = c['vedacao']
    if ve['tipo'] != 'concreto_projetado':
        return [['Vedação', 'sem vedação (solo entre estacas só por arqueamento)']]
    return [['Vedação — concreto projetado', f"espessura {n(ve['espessura'])} m; fck = {n(ve['fck'], 0)} MPa; "
                                            f"tela {M._bitola(ve['barras']['diameter'])} c/ "
                                            f"{n(ve['barras']['spacing'] * 100, 1)} cm"],
            ['Vedação — até', 'o fundo da escavação' if ve.get('cota_fim') is None else f"cota {n(ve['cota_fim'])} m"]]


# ---------------------------------------------------------------- 2. critérios


def _texto_s_execucao(cc) -> str:
    """Linha do critério `espacamento_livre_min_estaca` (item 8.30, D-140); None/0 = desligado."""
    s = float(cc.get('espacamento_livre_min_estaca', P.ESPACAMENTO_LIVRE_ESTACA_PADRAO) or 0.)
    if s <= 1e-9:
        return 'desligado em Critérios (só a regra de pilar da NBR 6118, 18.4.2.2)'
    return (f"{n(s * 1e3, 0)} mm ({_rotulo_criterio(cc, 'espacamento_livre_min_estaca')}; concretagem "
            'sem vibração/sob fluido — EN 1536 7.5.2, a conferir; o maior com a regra de pilar da '
            'NBR 6118)')


def _criterios(seg) -> list:
    cr, cc, c = seg['criteria'], seg['criteria']['cortina'], seg['cortina']
    H = c['H']
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    dH = PR.sobreescavacao(H, cc['sobreescavacao'], cc['sobreescavacao_fracao'], cc['sobreescavacao_max'])
    seg_txt = (f"FS sobre o passivo: Kp/Fp com Fp = {n(cc['Fp'])}" if cc['seguranca'] == 'Fp'
               else "EC7 DA1-C2: tg φ' e c' ÷ 1,25, q × 1,3, Fp = 1" if cc['seguranca'] == P.SEGURANCA_EC7
               else f"γ sobre a ficha: D = γ·D(Fp = 1) com γ = {n(cc['gamma_ficha'])}")
    if _coesao_ativo_usada(seg):
        # cortina.pressoes.pressoes: σa = Ka·σ'v − c'·Kac (`termo_c_ativo`) nos dois lados, zerado
        # onde negativo; as zonas zeradas recebem água (agua_na_fenda, padrão de pressoes_trecho)
        forma = ("σa = Ka·σ'v − 2c'·√Ka" if cr['method'] == 'Rankine' else "σa = Ka·cos δ·σ'v − 2c'·cos φ'·cos δ/(1 + sen(φ' + δ))")
        ativo = (f"{cr['method']}; c' considerado ({forma} ≥ 0, nos dois lados; zonas de tração: "
                 f"{_z_fenda_txt(seg)})")
        if cc['mefp'] and cc.get('z_fenda_max', 'ate_H') != 'sem_agua':
            ativo += (f"; c' característico (cauteloso); {'mínimo 0,20·σz' if cc['mefp'] == P.MEFP_SIGMA else 'MEFP ' + nu(cc['mefp_gamma'], 'gradiente', 0)} e água na fenda"
                      + (" só em camada com φ' = 0" if cc.get('agua_fenda_camadas', 'nao_drenadas') != 'todas' else ''))
    elif cc.get('coesao_ativo'):
        ativo = f"{cr['method']}; nenhuma camada com c' > 0"
    else:
        ativo = f"{cr['method']}; c' desprezado no ativo"
    motivo_sem_fenda = "nenhuma camada com c' > 0" if cc.get('coesao_ativo') else "c' desprezado no ativo"
    pares = [('Empuxo ativo', ativo),
             ('Empuxo passivo', ('Rankine (δ = 0)' if cc['delta_passivo'] == 'rankine'
                                 else "Coulomb com δ ≤ φ'/3") + f" ({_rotulo_criterio(cc, 'delta_passivo')})"),
             ('Regra da ficha', _METODO_FICHA.get(cc['metodo_ficha'], cc['metodo_ficha'])
              + f" ({_rotulo_criterio(cc, 'metodo_ficha')})"),
             ('Segurança da ficha', seg_txt + (f" ({_rotulo_criterio(cc, 'Fp')})" if cc['seguranca'] == 'Fp' else '')),
             ('Origem de Mk/Vk (hipótese adotada)',
              _ROTULO_ORIGEM[cc.get('origem_Mk_Vk', 'A')] + f" ({_rotulo_criterio(cc, 'origem_Mk_Vk')}); "
              'a ficha continua do equilíbrio com o fator de segurança'),
             ('Sobreescavação não prevista',
              ((f"ligada: ΔH = {n(cc['sobreescavacao_fracao'] * 100, 0)} %·H ≤ {n(cc['sobreescavacao_max'])} m "
                f"→ ΔH = {n(dH)} m") if cc['sobreescavacao'] else 'desligada')
              + f" ({_rotulo_criterio(cc, 'sobreescavacao')})"),
             ('Pressão mínima de fluido equivalente', _mefp_txt(seg)),
             ('Fendas de tração com água (z_fenda_max)',
              _z_fenda_txt(seg) if _coesao_ativo_usada(seg) else
              f"{_z_fenda_base(seg)} — sem efeito neste trecho ({motivo_sem_fenda}, sem zona de tração)"),
             ('Passivo 3D (espaçadas)', 'largura efetiva de Weißenbach (EAB), limitada a s — a conferir'
              if cc.get('passivo_3d', 'weissenbach') == 'weissenbach' else 'nenhum (passivo na largura D)'),
             ('FS da ruptura hidráulica de fundo', n(cc['fs_hidraulica'])),
             ('Limite do deslocamento do topo', f"{_fracao_H(cc['desloc_limite'])} = {_mm(cc['desloc_limite'] * H)} "
              f"(aviso até 3× = {_mm(3 * cc['desloc_limite'] * H)}; acima, Não atende — ELS)"),
             ('δ adotado do deslocamento',
              ('viga sobre molas (método b); balanço (a) informativo'
               if cc.get('deslocamento_metodo', 'viga_molas') == 'viga_molas' else 'máx(a; b)')
              + f" ({_rotulo_criterio(cc, 'deslocamento_metodo')})"),
             ('Deslocamento não governa', 'sim — δ > 3× o limite rebaixado a aviso (decisão do engenheiro)'
              if cc.get('deslocamento_nao_governa') else 'não (padrão)'),
             *([('Alívio do lado escavado', ("ligado: entre etapas, desconta da pressão guardada do lado escavado a queda do repouso, "
                 "K0·Δσ'v (solo retirado ou NA mais alto), como o GEO5 no Caso GEO5-A (opção de Critérios; D-191)")
                 if cc.get('molas_contido', 'repouso') == 'repouso' and cc.get('molas_apoios', 'patamar') != 'lineares' and c.get('linhas_tirante')
                 else "ligado em Critérios, sem efeito neste trecho: só atua com linhas de tirantes, lado contido a partir do repouso e molas com patamar (D-191)")]
               if cc.get('alivio_escavado') else []),
             ("Mola de Winkler em solo com c' > 0", "nh por φ' (Terzaghi/Meyerhof; padrão do 8.35)"
              if cc.get('mola_coesivo', 'phi') == 'phi' else
              _U.texto_fixo('argila mole, nh 271 kN/m³ (regra até o 8.34, escolhida em Critérios; conservador)')),
             ('Rigidez da estaca', f"EI = {n(cc['EI_fator'])}·Ecs·Ic ({_rotulo_criterio(cc, 'EI_fator')}; "
              'analogia: NBR 6118, 15.7.3 — 0,4 vigas, 0,8 pilares; ACI 318-19 — 0,70·Ig de pilares '
              'para cargas majoradas, 1,4 vezes isso em serviço)'),
             ('Tolerância de verticalidade (secantes)', f"{n(cc['tolerancia_verticalidade'] * 100, 1)} %"),
             ('Vão livre aceito sem vedação',
              (f"{n(cc['vao_livre_fracao_D'])}·D = {n(P.vao_livre_admissivel(cc, c['D']), 3)} m "
               f"({_rotulo_criterio(cc, 'vao_livre_fracao_D')})") if P.vao_livre_relativo(cc)
              else f"{n(cc['vao_livre_sem_vedacao'], 2)} m ({_rotulo_criterio(cc, 'vao_livre_sem_vedacao')})"),
             ('Taxa máxima da armadura sugerida (pré-dimensionamento)',
              f"ρ ≤ {n(float(cc.get('rho_max_sugestao', P.RHO_MAX_SUGESTAO_PADRAO)) * 100, 1)} % "
              f"({_rotulo_criterio(cc, 'rho_max_sugestao')}; a verificação usa 4 %, 8 % nas emendas)"),
             ('Bitola máxima da armadura sugerida (pré-dimensionamento)',
              f"Ø ≤ {n(float(cc.get('phi_max_sugestao', P.PHI_MAX_SUGESTAO_PADRAO)), 1)} mm "
              f"({_rotulo_criterio(cc, 'phi_max_sugestao')}; a verificação aceita qualquer Ø de "
              '10 mm a D/8)'),
             ('Espaçamento livre mínimo entre barras da estaca', _texto_s_execucao(cc)),
             ('ψ1 (sobrecarga, combinação frequente)', n(cr['psi1']))]
    return [M._kv(pares),
            M._tab(['Ação', 'γf desfavorável', 'Referência'],
                   [['Empuxo de terra', n(cr['gamma_earth']), 'NBR 6118:2026, Tab. 11.1; NBR 8681'],
                    ['Sobrecarga (e o seu empuxo)', n(cr['gamma_q']), 'NBR 6118:2026, Tab. 11.1 (variável)'],
                    ['Água', n(cr['gamma_water']), 'hipótese conservadora (sem fator próprio na norma)']],
                   larguras=[.36, .18, .46]),
            M._par('Ficha pelo equilíbrio-limite com as ações características e a segurança acima; '
                   'esforços de cálculo Md = γf·Mk e Vd = γf·Vk com o maior γf das ações presentes; '
                   'fissuração e deslocamento na combinação frequente (ψ1·q) — NBR 8681; '
                   'NBR 6118:2026, 11.7 e 11.8.3. Coeficientes da cortina são hipóteses adotadas, '
                   'editáveis em Critérios.')]


# ---------------------------------------------------------------- 3. pressões


def _pressoes(seg, r) -> list:
    pc = r.get('pressoes')
    fi = r['geotecnia'].get('ficha')
    c = seg['cortina']
    cc = seg['criteria']['cortina']
    sa = "σa(z) = Ka·(q + σ'v)" + (" − 2c'·√Ka ≥ 0" if _coesao_ativo_usada(seg) else '')
    if _mefp_efetiva(seg):
        # item 8.32 (P1.4; D-144): envoltória ponto a ponto do lado contido
        sa = ("σa(z) + u_fenda(z) = máx[máx(Ka·(q + σ'v)" + (" − 2c'·√Ka" if _coesao_ativo_usada(seg) else '')
              + "; 0) + u_fenda(z); " + ("0,20·σ'v" if cc['mefp'] == P.MEFP_SIGMA else 'k_min·z') + "]")
    sp = ('passivo de cálculo = σp/Fp' if cc['seguranca'] == 'Fp'
          else "ficha com tg φ' e c' ÷ 1,25 e q × 1,3, Fp = 1 (EC7 DA1-C2)" if cc['seguranca'] == P.SEGURANCA_EC7
          else 'passivo pleno (Fp = 1; γ sobre a ficha)')
    b = [M._eq([("Ka = tg²(45° − φ'/2) (Rankine) ou Coulomb com δ;   Kp = tg²(45° + φ'/2) (δ = 0)",
                 'Das, cap. 7 e 9; Bowles, cap. 11'),
                (f"{sa};   σp(z) = Kp·σ'v + 2c'·√Kp;   {sp}", 'Das, cap. 7 e 9; CIRIA C580'),
                ("u(z) = γw·(z − z_w) dos dois lados (hidrostática, sem percolação);   água líquida = u_c − u_e",
                 _U.texto_fixo('γw = 10 kN/m³'))])]
    if pc is None:
        return b + [M._aviso('Pressões não calculadas (ver a ficha e as pendências do trecho).')]
    fa = None if fi is None else fi.agua_escavado
    b.append(M._kv([('Fundo de projeto H; sobreescavação ΔH', f"{n(pc.H)} m; {n(pc.delta_H)} m"),
                    ('Fundo de cálculo z_f = H + ΔH', f"{n(pc.z_fundo)} m"),
                    ('NA do lado contido (z)', '—' if pc.z_w_contido is None else f"{n(pc.z_w_contido)} m"),
                    ('Água do lado escavado (cenário adotado)', _AGUA.get(fa or pc.agua_escavado, '—')
                     + ('' if pc.z_w_escavado is None else f" — z = {n(pc.z_w_escavado)} m")),
                    ('Fendas de tração (z)', '; '.join(f"{n(a)} a {n(b_)} m" for a, b_ in pc.fendas) or 'nenhuma')]))
    b += _fendas_p1(seg, r, pc)
    linhas = []
    z_pe = None if fi is None or fi.eq is None else (fi.z_pe if fi.z_pe is not None else fi.eq.z_pe)
    nomes = seg['soil'].get('layers') or []
    for k, (z0, z1, phi) in enumerate(pc.phi_camadas):
        if z_pe is not None and z0 >= z_pe:      # item 8.42: até o pé
            break
        linhas.append([(nomes[k].get('name') if k < len(nomes) else None) or str(k + 1),
                       f"{n(z0)} a {n(min(z1, pc.z_max) if z_pe is None else min(z1, z_pe))}", n(phi, 1),
                       n(pc.Ka_camadas[k], 3), n(pc.Kp_camadas[k], 3), n(pc.delta_passivo[k], 1)])
    b += [M._sub('Coeficientes de empuxo por camada'),
          M._tab(['Camada', 'z (m)', "φ' (°)", 'Ka', 'Kp', 'δ passivo (°)'], linhas)]
    # pressões características por metro nos pontos de quebra, no fundo, em z0 e no pé
    extra = {pc.H, pc.z_fundo}
    if fi is not None and fi.eq is not None:
        extra |= {fi.eq.z0, fi.z_pe if fi.z_pe is not None else fi.eq.z_pe}
    z_lim = max(extra) if fi is not None and fi.eq is not None else pc.z_max
    zs = sorted({round(z, 2) for z in list(pc.quebras) + list(extra) if 0. <= z <= z_lim + 1e-9})
    if len(zs) > 16:
        passo = -(-len(zs) // 16)
        zs = zs[::passo] + ([zs[-1]] if zs[-1] not in zs[::passo] else [])

    def val(d, z):
        z = min(max(z, d.z_ini), d.z_fim)
        try:
            return d.valor(z, 'acima' if z >= d.z_fim - 1e-9 else 'abaixo')
        except Exception:             # noqa: BLE001 — fora do domínio do diagrama
            return None
    tab = [[n(z), nt(val(pc.ativo, z), 'pressao'), nt(val(pc.u_contido, z), 'pressao'), nt(val(pc.u_escavado, z), 'pressao'),
            nt(val(pc.passivo, z), 'pressao')] for z in zs]
    b += [M._sub(ru('Pressões características por metro de cortina (kPa)', 'pressao')),
          M._tab(['z (m)', 'σa ativo', 'u contido', 'u escavado', 'σp passivo pleno'], tab),
          M._par('Valores logo abaixo de cada profundidade (nas descontinuidades, o valor de baixo). Na '
                 'ficha e nos esforços as pressões entram por estaca armada, com as larguras de cálculo '
                 '(seção "Larguras de cálculo por estaca") e o passivo dividido por Fp; o diagrama por '
                 'estaca do equilíbrio adotado está na figura da seção "Esforços na estaca".')]
    if c.get('na_contido') is not None and fa:
        b.append(M._par('Com NA do lado contido acima do fundo, a ficha calcula os cenários de água do lado '
                        'escavado e adota o que governa; os esforços fazem a envoltória dos dois.'))
    if pc.hipoteses:
        b += [M._sub('Hipóteses das pressões'), M._lista([_U.texto_fixo(h) for h in pc.hipoteses])]
    return b


_TERMO = {'solo': "solo: máx(Ka·(q + σ'v) − 2c'·√Ka; 0)",
          'agua_fenda': "água na fenda: solo + u_fenda = γw·(z − z_início)",
          'k_min': 'fluido mínimo: k_min·z',
          'nulo': 'nulo (sem empuxo ativo nem água de fenda)'}


def _fendas_p1(seg, r, pc) -> list:
    """Item 8.32 (P1 da especificação; D-144): z_c, z_fenda_max adotado, termo da envoltória que
    governa por faixa de z e o quadro comparativo (a) hipótese adotada × (b) c' = 0 no ativo, sem
    água na fenda (`cortina.fenda.trava_fenda`), com o aviso da trava. Só leitura dos resultados."""
    if not _coesao_ativo_usada(seg) and not pc.mefp_ativa:
        return []
    b = [M._sub("Fendas de tração e pressão mínima — Hipótese adotada")]
    lim = pc.z_fenda_lim
    if pc.z_c is None:
        zc = 'sem zona de tração no ativo'
    else:
        zc = f"z_c = {n(pc.z_c)} m (fim da zona de tração do ativo, σa = 0 acima)"
    if lim is None:
        zf = "z_fenda_max = z_c (água em toda a zona de tração)"
    elif lim <= 1e-9:
        zf = 'sem água na fenda (vale só o NA informado)'
    else:
        orig = ('fundo de cálculo H + ΔH' if pc.z_fenda_modo == 'ate_H' else 'valor informado')
        zf = f"z_fenda_max = {n(lim)} m ({orig}); água de fenda até mín(z_c; z_fenda_max), nenhuma abaixo"
    agua = '; '.join(f"{n(a)} a {n(z)} m" for a, z in pc.fendas_agua) or 'nenhum'
    nota_soma = pc.mefp_ativa and bool(pc.fendas_agua)
    com_c = _coesao_ativo_usada(seg) and not (lim is not None and lim <= 1e-9)
    if com_c and seg['criteria']['cortina'].get('agua_fenda_camadas', 'nao_drenadas') != 'todas':
        zf = (f"só em camada com φ' = 0: {zf}; em camada com φ' > 0, sem água, "
              + ('vale a pressão mínima' if pc.mefp_ativa else 'sem pressão mínima, empuxo ativo nulo na zona de tração'))
    elif com_c:
        zf = f"em todas as camadas, inclusive as com φ' > 0 (fora do padrão): {zf}"
    b.append(M._kv([('Profundidade da zona de tração', zc),
                    ('Água na fenda (Hipótese adotada)', zf),
                    ('Trechos com água de fenda (z)', agua),
                    ('Pressão mínima de fluido equivalente', _mefp_txt(seg))]))
    z_lim = None
    fi = r['geotecnia'].get('ficha')
    if fi is not None and fi.eq is not None:
        z_lim = fi.z_pe if fi.z_pe is not None else fi.eq.z_pe
    linhas = []
    for z1, z2, termo in pc.governa:
        if z_lim is not None and z1 >= z_lim - 1e-9:
            break
        z2v = z2 if z_lim is None else min(z2, z_lim)
        linhas.append([f"{n(z1)} a {n(z2v)}", _TERMO[termo]])
    if nota_soma:
        b.append(M._par('A partir do 8.32 a pressão mínima é envoltória da água de fenda, não soma — '
                        'ver CHANGELOG (projetos com a pressão mínima ligada e água na fenda podem ter '
                        'ficha e momento menores que antes).'))
    if linhas:
        sigma = seg['criteria']['cortina']['mefp'] == P.MEFP_SIGMA
        b += [M._par("Envoltória ponto a ponto do lado contido: σa + u_fenda = máx[máx(Ka·(q + σ'v) − "
                     + ("c'·Kac; 0) + u_fenda; 0,20·σ'v], com σ'v sem a sobrecarga (D-172). " if sigma else "2c'·√Ka; 0) + u_fenda; k_min·z] (CIRIA C580). ")
                     + "Termo que governa em cada faixa:"),
              M._tab(['z (m)', 'Termo que governa'], linhas, larguras=[.25, .75])]
    tr = (r.get('base') or {}).get('trava_fenda')
    if tr:
        b += [M._sub("Comparação com o caso sem coesão no ativo"),
              M._tab(['Caso', 'Ficha D (m)', ru('Mk (kN·m/estaca)', 'momento_estaca')],
                     [['(a) Hipótese adotada', _m(tr['D']), '—' if tr['Mk'] is None else nt(tr['Mk'], 'momento_estaca', 1)],
                      ["(b) c' = 0 no ativo, sem água na fenda", _m(tr['D_ref']),
                       '—' if tr['Mk_ref'] is None else nt(tr['Mk_ref'], 'momento_estaca', 1)]],
                     larguras=[.5, .25, .25])]
        if tr['aviso']:
            b.append(M._aviso(tr['texto']))
    return b


# ---------------------------------------------------------------- conferência da ficha (item 8.37g; D-156)
_LADO_CONF = {'ativo': 'ativo', 'agua': 'água líquida', 'passivo': 'passivo'}
_G_CONF = {'kN·m': 'momento', 'kN': 'forca'}      # unidade de `conferencia` (por estaca) → grandeza (item 8.78b)


def _conferencia(r) -> list:
    """Conferência da ficha (`cortina.conferencia`): a conta manual por figuras, FS = Mp/Ma, d e a ficha;
    Mk, Vk e C por metro e por estaca. Só leitura do resumo."""
    cf = (r.get('resumo') or {}).get('conferencia')
    if not cf:
        return [M._aviso('Conferência da ficha não disponível (ver a ficha e as pendências do trecho).')]
    b = []
    if cf['modo'] == 'equilibrio':
        C = ('o ponto de rotação z0' if cf['z_c'] == cf['z0'] else
             'o pé imposto' if cf['imposta'] else 'o pé adotado')
        b.append(M._eq([('Momentos em relação a C (' + C + f", z = {n(cf['z_c'])} m); FS = Mp/Ma com o passivo pleno; "
                         'Ma = ativo + água líquida', 'Hachich et al.; Alonso; Das, cap. 9')]))
        b.append(M._tab(['Figura', 'Lado', 'Forma', 'z (m)', ru('Pressão base (kPa)', 'pressao'), ru('Força (kN/m)', 'forca_m'),
                         'Braço até C (m)', ru('Momento (kN·m/m)', 'momento_m')],
                        [[f['nome'], _LADO_CONF[f['lado']], f['forma'], f"{n(f['z1'])} a {n(f['z2'])}",
                          nt(abs(f['base']), 'pressao', 2), nt(f['forca'], 'forca_m', 2), n(f['braco'], 2), nt(f['momento'], 'momento_m', 2)]
                         for f in cf['figuras']],
                        larguras=[.08, .14, .13, .15, .13, .12, .12, .13]))
        fs = '—' if cf['FS'] is None else n(cf['FS'], 2)
        if cf['z_c'] == cf['z0'] and cf['FS'] is not None:
            fs += ' (= Fp do equilíbrio, por construção)'
        ex = '' if cf['Fp_exigido'] is None else f" (Fp exigido {n(cf['Fp_exigido'], 2)})"
        pares = [('Ea (ativo + água líquida); ponto de aplicação até C',
                  f"{nu(cf['Ea'], 'forca_m', 2)}; {'—' if cf['y_a'] is None else n(cf['y_a'], 2)} m"),
                 ('Ep (passivo pleno); ponto de aplicação até C',
                  f"{nu(cf['Ep'], 'forca_m', 2)}; {'—' if cf['y_p'] is None else n(cf['y_p'], 2)} m"),
                 ('Ma; Mp', f"{nt(cf['Ma'], 'momento_m', 2)}; {nu(cf['Mp'], 'momento_m', 2)}"),
                 ('FS = Mp/Ma, conta manual' + (' (informativo no método completo)' if cf['informativo'] else
                                                ' (sem o ×1,2 e sem a contraforça)'), fs + ex),
                 ('Estado da ficha (critério do método)', cf['estado_ficha']),
                 ('Ponto de rotação z0; d = z0 − H' + (f" ({cf['rotulo_eq']})" if cf['imposta'] else ''),
                  f"{n(cf['z0'])} m; {n(cf['d'])} m")]
        if cf['fator']:
            pares.append(('Ficha de cálculo f = d; × 1,2 (Blum, para garantir o engaste)',
                          f"{n(cf['f_calculo'])} m; {n(cf['f_calculo'] * cf['fator'])} m"))
            if cf['gamma_ficha']:
                pares.append(('× γ da ficha', n(cf['gamma_ficha'], 2)))
        else:
            pares.append(('R abaixo de z0 (método completo)', nu(cf['R_metro'], 'forca_m', 1)))
        if cf['imposta'] and cf['ficha_necessaria'] is not None:
            pares.append(('Ficha necessária', f"{n(cf['ficha_necessaria'])} m"))
        pares.append(('Ficha adotada; pé', f"{n(cf['ficha_adotada'])} m" + (' (imposta)' if cf['imposta'] else '')
                      + f"; z = {n(cf['z_pe'])} m"))
        if cf['FS_criterio'] is not None:
            pares.append((f"{cf['rotulo_criterio']} pelo critério do método (ficha imposta)",
                          f"{n(cf['FS_criterio'], 2)} (exigido {n(cf['exigido_criterio'], 2)})"))
        if cf['agua_escavado']:
            pares.append(('Cenário da água do lado escavado', cf['agua_escavado']))
        if cf.get('fs_tg') is not None:           # item 8.40c (D-159)
            pares.append(("Fs equivalente sobre tg φ' e c', com Fp = 1 (informativo)", n(cf['fs_tg'], 2)))
        if cf['z_c'] != cf['z_pe'] and cf['FS_pe'] is not None:
            pares.append(('FS = Mp/Ma com C no pé adotado', n(cf['FS_pe'], 2)))
        b.append(M._kv(pares))
    else:
        b.append(M._par(cf['nota']))
    if cf['esforcos']:
        b.append(M._tab(['Esforço', 'Por metro de cortina', 'Por estaca'],
                        [[x['rotulo'], nu(x['metro'], _G_CONF[x['unidade']] + '_m', 1), nu(x['estaca'], _G_CONF[x['unidade']], 1)]
                         for x in cf['esforcos']], larguras=[.4, .3, .3]))
        if cf.get('nota_esforcos'):
            b.append(M._par(cf['nota_esforcos']))
    return b


# ---------------------------------------------------------------- 4. ficha


def _ficha(seg, r) -> tuple[list, str | None]:
    g = r['geotecnia']
    fi = g.get('ficha')
    cks = [k for k in g['checks'] if k.get('origem') == 'ficha']
    b = [M._eq([('Método completo: ΣH = 0 e ΣM = 0 no pé, com a inversão linear das pressões abaixo do ponto '
                 'de rotação z0 (transição até o pé)', 'Das, cap. 9; Bowles, cap. 13'),
                ('Blum simplificado: ΣM(z0) = 0 com a contraforça C = ΣH concentrada em z0; pé = H + 1,2·(z0 − H)',
                 'Hachich et al.; Padfield & Mair, CIRIA 104'),
                ('Contraforça: ∫ (passivo do lado contido − ativo do lado escavado)/Fp de z0 ao pé ≥ C',
                 'Blum; Hachich et al.'),
                ('Segurança: passivo/Fp (ou D = γ·D(Fp = 1)); ficha imposta → FS obtido ≥ FS exigido',
                 'Padfield & Mair; Das; Bowles')]
               + ([("EC7 DA1-C2: φd = atan(tg φ'/1,25), c'd = c'/1,25, qd = 1,3·q, Fp = 1; D = máx(D de cálculo; D característica); Md = máx(γf·Mk; M de C2), Vd idem",
                    'EN 1997-1:2004, Tab. A.3 e A.4')] if seg['criteria']['cortina']['seguranca'] == P.SEGURANCA_EC7 else []))]
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    b.append(M._par(FI.FRASE_Z0))         # item 8.38 (P7.4; D-143 q.8): definição única do z0
    if fi is None:
        return b + _verifs(cks), _estado_secao(cks)
    hip = set(g.get('hipoteses') or [])
    gr = 'forca_estaca' if fi.largura is not None else 'forca_m'
    linhas = []
    # item 8.29 (D-138): na regra 'completo' o Blum entra como linha INFORMATIVA (não governa)
    for chave, attr in (('completo', 'completo'), ('blum', 'blum'), ('blum', 'blum_informativo')):
        x = getattr(fi, attr, None)
        if x is None:
            continue
        rc = 'C (contraforça)' if chave == 'blum' else 'R (abaixo de z0)'
        info = attr == 'blum_informativo'
        linhas.append([_NOME_METODO[chave] + (' (informativo)' if info else ''), x.estado,
                       _m(x.D_sem_fator), _m(x.D_necessaria),
                       _m(x.z0), f"{rc} = {nu(x.R, gr, 1)}" if x.R is not None else '—',
                       'não (informativo)' if info else ('sim' if fi.metodo_adotado == chave else 'não')])
    b += [M._tab(['Método', 'Estado', 'D com Fp = 1', 'D de projeto', 'z0', 'Reação', 'Adotado'], linhas,
                 estado=1, larguras=[.17, .13, .13, .13, .1, .24, .1]),
          M._kv([('Ficha adotada D (do fundo de projeto)', _m(fi.D_adotada)),
                 ('Método adotado', _NOME_METODO.get(fi.metodo_adotado, fi.metodo_adotado or '—')
                  + f" (regra: {_METODO_FICHA.get(fi.metodo, fi.metodo)})"),
                 ('Pé da estaca', '—' if fi.z_pe is None else
                  f"z = {n(fi.z_pe)} m (cota {n(P.cota_topo_cortina(seg) - fi.z_pe)} m)"),
                 ('Comprimento da estaca (arrasamento ao pé)', _m(fi.comprimento)),
                 ('Segurança', f"Fp = {n(fi.Fp)}; γ = {n(fi.gamma_ficha)}"
                  + ('' if fi.FS_obtido is None else f"; FS obtido = {n(fi.FS_obtido)} (exigido {n(fi.FS_exigido)})")),
                 ('Água do lado escavado', _AGUA.get(fi.agua_escavado, 'cenário único'))])]
    if getattr(fi, 'parametros_calculo', False):
        b.append(_parametros_ec7(P.com_etapa_final(seg)))
    b += _verifs(cks, tirar=hip)
    return b, _estado_secao(cks)


def _parametros_ec7(seg):
    """Tabela dos parâmetros de cálculo da ficha na opção EC7 DA1-C2, para refazer a conta pela memória (D-164)."""
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
    d = FI._segmento_ec7(seg)
    pc = PR.pressoes_trecho(d, z_max=seg['cortina']['H'] * 4.)
    ks, kd = seg['soil'].get('layers') or [seg['soil']], d['soil'].get('layers') or [d['soil']]
    linhas = [[str(i + 1), n(a['phi']), n(b['phi']), nt(a.get('c') or 0., 'pressao'), nt(b['c'], 'pressao'), n(kp)]
              for i, (a, b, kp) in enumerate(zip(ks, kd, pc.Kp_camadas))]
    return M._tab([f"Parâmetros de cálculo (EC7 DA1-C2; q = {nt(seg['soil'].get('q') or 0., 'pressao')} → qd = {nu(d['soil']['q'], 'pressao')}): camada",
                   "φ' (°)", 'φd (°)', ru("c' (kPa)", 'pressao'), ru("c'd (kPa)", 'pressao'), 'Kp,d'], linhas)


# ---------------------------------------------------------------- 5. larguras


def _larguras(seg, r) -> list:
    fi = r['geotecnia'].get('ficha')
    c = seg['cortina']
    larg = None if fi is None else fi.largura
    b = [M._eq([('ESPACADA: ativo e água em s; passivo em D (ou na largura efetiva de Weißenbach ≤ s)',
                 'Bowles, cap. 13; EAB R 14'),
                ('JUSTAPOSTA: s nos dois lados;   SECANTE: 2·s por secundária armada (primárias fora da resistência)',
                 'CIRIA C580'),
                ("Weißenbach: b_e(t) = b + 0,9·tg φ'·t (b ≥ 0,3·t); b < 0,3·t → o menor entre esse e "
                 "1,25·(0,30 + 0,60·tg φ')·√(b·t/0,3); b = D; b_e ≤ s",
                 'Weißenbach & Hettler, Gl. 2.6-1/2.6-8 — a conferir')])]
    if larg is None:
        return b + [M._aviso('Larguras não disponíveis (ficha não calculada).')]
    b.append(M._kv([('Espaçamento de cálculo s (real do trecho)', f"{n(larg['s'], 3)} m"),
                    ('Largura do ativo e da água', f"{n(larg['ativo'], 3)} m"),
                    ('Largura base do passivo', f"{n(larg['passivo'], 3)} m"
                     + (' (limitada ao espaçamento)' if larg.get('passivo_limitado') else '')),
                    ('Ganho 3D do passivo', 'Weißenbach (EAB), limitado a s — a conferir'
                     if larg.get('passivo_3d') == 'weissenbach' else 'nenhum'),
                    ('Espaçamento entre estacas armadas', f"{n(larg['espacamento_armadas'], 3)} m "
                     '(por metro = valor por estaca ÷ este espaçamento)')]))
    w = [h for h in (r['geotecnia'].get('hipoteses') or []) if 'WEISSENBACH' in h or 'Weißenbach' in h]
    if w:
        b += [M._sub('Fonte da largura efetiva do passivo'), M._par(w[0])]
    if c['tipo'] == 'SECANTE':
        b.append(M._par('Secante: as primárias sem armadura não entram na resistência nem na rigidez; cada '
                        'secundária armada recebe a faixa 2·s.'))
    return b


# ---------------------------------------------------------------- 6. esforços


# item 8.34 (P4; D-146): fórmula da origem de Mk/Vk e rótulo curto de cada opção
_FORMULA_ORIGEM = {
    'A': ('Mk, Vk = maiores entre o equilíbrio de projeto (passivo/Fp) e o passivo pleno (Fp = 1) com a '
          'ficha adotada;   Md = γf·Mk;   Vd = γf·Vk', 'NBR 8681; NBR 6118:2026, Tab. 11.1'),
    'B': ('Mk, Vk = máximos do equilíbrio-limite com Fp = 1 (a viga sobre molas só informa);   Md = γf·Mk;   '
          'Vd = γf·Vk', 'NBR 8681; NBR 6118:2026, Tab. 11.1; CIRIA C580'),
    'C': ('Md, Vd = ações × γf (empuxo de terra, sobrecarga, água) e passivo pleno sem fator, equilíbrio-limite;   '
          'Mk = Md/γf (equivalente)',
          'NBR 8681; EN 1997-1, DA1-C1'),
}
_ROTULO_ORIGEM = {'A': 'A — maior entre o equilíbrio com Fp e o passivo pleno',
                  'B': 'B — passivo pleno (Fp = 1), equilíbrio-limite',
                  'C': 'C — ações × γf e passivo pleno (EC7 DA1-C1)'}


def _linhas_origem(esf, cc, gm) -> list:
    """Hipótese adotada (origem de Mk/Vk) e, informativas, o Md das outras duas opções."""
    op = getattr(esf, 'origem', 'A')
    ops = getattr(esf, 'opcoes', None) or {}
    ad = ops.get(op) or {}
    txt = f"{_ROTULO_ORIGEM[op]} ({_rotulo_criterio(cc, 'origem_Mk_Vk')})"
    if ad.get('fallback'):
        txt += '; pé adotado mais curto que o do equilíbrio-limite: esforços pela opção A (conservador)'
    out = [('Hipótese adotada (origem de Mk/Vk)', txt)]
    for o in ('A', 'B', 'C'):
        if o == op or o not in ops:
            continue
        x = ops[o]
        extra = '; pé adotado curto, igual à A' if x.get('fallback') else ''
        out.append((f'Informativo: Md pela opção {o}',
                    f"{nu(x['Md'], gm, 1)} (Mk = {nt(x['Mk'], gm, 1)}{extra}) — não usado no dimensionamento"))
    return out


def _esforcos(r) -> list:
    esf = r['base'].get('esforcos')
    cc = r['base']['seg']['criteria']['cortina']
    op = getattr(esf, 'origem', None) or cc.get('origem_Mk_Vk', 'A')
    b = [M._eq([('V(z) = ∫ p dz;   M(z) = ∫ p·(z − ζ) dζ — pressão líquida do equilíbrio (Blum: com C em z0)',
                 'Das, cap. 9; Bowles, cap. 13'),
                _FORMULA_ORIGEM[op]])]
    if esf is None or esf.estaca is None and esf.metro is None:
        msg = (r['base'].get('erros') or {}).get('esforcos') or (esf.mensagem if esf else '—')
        return b + [M._aviso(f'Esforços não calculados: {msg}')]
    e = esf.estaca if esf.estaca is not None else esf.metro
    gm, gv = ('momento_estaca', 'forca_estaca') if esf.estaca is not None else ('momento_m', 'forca_m')
    un_m, un_v = _U.ut(gm), _U.ut(gv)
    # item 8.34 (D-146): os casos da opção C (ações × γf) têm valores DE CÁLCULO, ao lado dos característicos
    from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
    fat = set(ES.CASOS_C) | set(ES.CASOS_C_LIMITE)
    linhas = [[x.descricao + (' (de cálculo)' if x.nome in fat else ''), n(x.Fp), nt(x.Mmax, gm, 1), n(x.z_Mmax),
               nt(x.Vmax, gv, 1), n(x.z_Vmax),
               ('M' if x.nome == esf.caso_M else '') + (' e ' if x.nome == esf.caso_M and x.nome == esf.caso_V else '')
               + ('V' if x.nome == esf.caso_V else '')] for x in esf.casos]
    # nomes de coluna únicos: a tela monta as linhas como dicionários (coluna → valor)
    b += [M._tab(['Caso', 'Fp', f'Mmáx ({un_m})', 'z de Mmáx (m)', f'Vmáx ({un_v})', 'z de Vmáx (m)', 'Governa'],
                 linhas,
                 larguras=[.36, .07, .13, .08, .13, .08, .15]),
          M._kv(_linhas_origem(esf, cc, gm) +
                [('Mk; Md', f"{nt(e['Mk'], gm, 1)}; {nu(e['Md'], gm, 1)}"),
                 ('Vk; Vd', f"{nt(e['Vk'], gv, 1)}; {nu(e['Vd'], gv, 1)}"),
                 ('γf', n(esf.gamma_f)),
                 ('Profundidade de Mmáx; de Vmáx', f"z = {n(esf.z_Mmax)} m; z = {n(esf.z_Vmax)} m")]
                + ([('Por metro de cortina (÷ ' + n(esf.espacamento_armadas, 3) + ' m)',
                     f"Mk = {nu(esf.metro['Mk'], 'momento_m', 1)}; Vk = {nu(esf.metro['Vk'], 'forca_m', 1)}")]
                   if esf.estaca is not None and esf.metro is not None else [])),
          dict(tipo='figura_cortina', trecho=r['base']['i'], vista='diagramas'),
          M._par('Figura: pressões por estaca armada do equilíbrio adotado (ativo, água líquida, passivo/Fp e '
                 'pressão líquida), M e V característicos dos casos que governam e deslocada estimada '
                 '(viga sobre apoio elástico, combinação frequente). M > 0 traciona a face do lado contido.')]
    if esf.mensagem and esf.estado != M.ATENDE:
        b.append(M._aviso(esf.mensagem))
    if getattr(esf, 'aviso_viga', None):          # item 8.40b (D-158)
        b.append(M._aviso(esf.aviso_viga))
    return b


# ---------------------------------------------------------------- 7. seção circular


def _secao_circular(r) -> tuple[list, str | None]:
    est = r['estrutura']
    cks = [k for k in est['checks'] if k.get('origem') in ('flexao', 'cortante')]
    el = (est.get('elementos') or {}).get('estaca') or {}
    fl, ct = el.get('flexao') or {}, el.get('cortante') or {}
    b = [M._eq([('MRd por compatibilidade de deformações com barras discretas, N = peso próprio (γf = 1,0); '
                 'parábola-retângulo σc = 0,85·ηc·fcd·[1 − (1 − εc/εc2)^n], sem o fator 0,9',
                 'NBR 6118:2026, 8.2.10.1 e 17.2.2; NBR 8681'),
                ('εs ≥ εyd = fyd/Es (barra mais tracionada; domínios 2 e 3);   As ≥ máx(Md,mín; '
                 '0,15 %; 0,4 %·Ac);   As ≤ 4 %·Ac',
                 'NBR 6118:2026, 17.2.2; 17.3.5.2.1; 17.3.5.3'),
                ('VSd ≤ VRd2 = 0,27·αv2·fcd·bw·d;   VSd ≤ VRd3 = Vc0 + Vsw (bw, d: menor de duas leituras)',
                 'NBR 6118:2026, 17.4.2.2; Feltham'),
                ('Espiral: Ø_t ≥ máx(5 mm; Ø/4); passo ≤ 200 mm, D, 12·Ø', 'NBR 6118:2026, 18.4.3')])]
    pares = []
    if fl:
        pares += [('Md; MRd', f"{nt(fl.get('Md'), 'momento_estaca', 1)}; {nu(fl.get('MRd'), 'momento_estaca', 1)}"),
                  ('As', '—' if fl.get('As') is None else f"{n(fl['As'] * 1e4)} cm²"),
                  ('εs; εyd (domínio)',
                   '—' if fl.get('eps_s') is None else
                   f"{n(fl['eps_s'] * 1000, 2)} ‰; {n(fl.get('eps_yd') * 1000, 2)} ‰ "
                   f"(domínio {fl.get('dominio')})"),
                  ('x/d (informativo)', n(fl.get('x_d'), 3))]
    if ct:
        pares += [('VSd; VRd2; VRd3', f"{nt(ct.get('VSd'), 'forca', 1)}; {nt(ct.get('VRd2'), 'forca', 1)}; {nu(ct.get('VRd3'), 'forca', 1)}")]
    if pares:
        b.append(M._kv(pares))
    if fl:
        from estructo.fundacoes.cortinas.motor.cortina import secao_circular as SC
        b.append(M._par(SC.FRASE_XD))     # item 8.38 (P7.3 → x/d só informativo; D-139, D-143 q.1)
    b.append(_tabela_checks(cks))
    b += _verifs(cks)
    return b, _estado_secao(cks)


def _secao_por_origem(r, origens, grupo='estrutura', eqs=None, extra=()) -> tuple[list, str | None]:
    cks = [k for k in r[grupo]['checks'] if k.get('origem') in origens]
    b = [M._eq(eqs)] if eqs else []
    if len(cks) > 1:
        b.append(_tabela_checks(cks))
    b += _verifs(cks)
    b += [M._aviso(a) for a in extra]
    return b, _estado_secao(cks)


# ---------------------------------------------------------------- 13. deslocamento


def _com_apoios(r) -> bool:
    """Item 8.37b (D-153): a análise mostrada (fase portadora) é uma fase COM apoios — deslocamento
    da viga sobre molas com apoios (δ = máx|y| da estaca), não do balanço."""
    return bool((((r.get('base') or {}).get('seg') or {}).get('_fase') or {}).get('apoios'))


def _deslocamento_apoios(r) -> tuple[list, str | None]:
    """Seção do deslocamento da fase com apoios (item 8.37b, revisão 2; D-153): δ = máx|y| ao longo
    da estaca da viga sobre molas com apoios, combinação frequente."""
    g = r['geotecnia']
    des = g.get('deslocamento')
    cks = [k for k in g['checks'] if k.get('origem') == 'deslocamento']
    b = [M._eq([('Viga sobre molas com apoios (diferenças finitas): estaca da cabeça ao pé, apoios (laje, '
                 'estronca, tirante) nas cotas, molas do solo abaixo do fundo com patamar; EI = fator·Ecs·Ic',
                 'MELHORIAS_CORTINAS P2.6; NBR 6118:2026, 15.7.3 e 8.2.8'),
                ('δ = máx|y(z)| ao longo da estaca, na combinação frequente (ψ1·q)',
                 'NBR 8681; NBR 6118:2026, 11.8.3.1'),
                ('δ ≤ limite atende; até 3·limite aviso; acima, Não atende (ELS — deslocamento)',
                 'CIRIA C580; decisão do engenheiro')])]
    if des:
        if des.get('estado') == 'Não atende':
            b.append(M._aviso('Não atende (ELS — deslocamento): deslocamento máximo da estaca acima de 3 vezes o '
                              'limite — rever os apoios (rigidez, posição), D ou a ficha; conferir as molas; '
                              'ou, sem vizinhos/redes, marcar "deslocamento não governa" em Critérios.'))
        elif des.get('nao_governa'):
            b.append(M._aviso('AVISO: deslocamento máximo da estaca acima de 3 vezes o limite rebaixado a aviso '
                              '— "deslocamento não governa" (sem vizinhos/redes), decisão do engenheiro.'))
        elif des.get('aviso'):
            b.append(M._aviso('AVISO: deslocamento máximo da estaca acima do limite (até 3 vezes) — rever os '
                              'apoios, D ou a ficha se o deslocamento importar para vizinhos e redes.'))
        b.append(M._kv([('δ máximo da estaca (viga com apoios)', _mm(des.get('delta'))),
                        ('Limite; 3 × limite', f"{_mm(des.get('limite'))}; "
                                               f"{_mm(None if des.get('limite') is None else 3 * des['limite'])}"),
                        ('EI por estaca', '—' if des.get('EI') is None else nu(des['EI'], 'EI', 0))]))
    b += _verifs(cks)
    b += [M._aviso(a) for a in (des or {}).get('avisos', [])
          if 'AVISO' not in a and not a.startswith('Não atende (ELS')]
    return b, _estado_secao(cks)


def _deslocamento(r) -> tuple[list, str | None]:
    if _com_apoios(r):
        return _deslocamento_apoios(r)
    g = r['geotecnia']
    des = g.get('deslocamento')
    cks = [k for k in g['checks'] if k.get('origem') == 'deslocamento']
    cc_des = (((r.get('base') or {}).get('seg') or {}).get('criteria') or {}).get('cortina') or {}
    b = [M._eq([('(a) balanço engastado no ponto de rotação: δ = (1/EI)·∫ M·z dz;   EI = fator·Ecs·Ic',
                 'NBR 6118:2026, 15.7.3 e 8.2.8'),
                ("(b) viga sobre apoio elástico (Winkler) por diferenças finitas; k = nh·z (φ' > 0, com ou sem c') "
                 'ou kh·D (kh = 67·su/D com φ\' = 0); nh/kh informado por camada tem prioridade',
                 'Hetényi; Terzaghi; Davisson — a conferir'),
                (('δ = δ(b), viga sobre molas ((a) informativo)' if cc_des.get('deslocamento_metodo', 'viga_molas')
                  == 'viga_molas' else 'δ = máx(a; b)')
                 + ': δ ≤ limite atende; até 3·limite aviso; acima, Não atende (ELS — deslocamento)',
                 'CIRIA C580; decisão do engenheiro')])]
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    b.append(M._par(FI.FRASE_Z0))         # item 8.38 (P7.4): o mesmo z0 do balanço (a)
    if des:
        if des.get('estado') == 'Não atende':
            b.append(M._aviso('Não atende (ELS — deslocamento): deslocamento estimado do topo acima de 3 vezes o '
                              'limite — rever D, s, ficha ou apoio; conferir as molas; ou, sem vizinhos/redes, '
                              'marcar "deslocamento não governa" em Critérios.'))
        elif des.get('nao_governa'):
            b.append(M._aviso('AVISO: deslocamento acima de 3 vezes o limite rebaixado a aviso — '
                              '"deslocamento não governa" (sem vizinhos/redes), decisão do engenheiro.'))
        elif des.get('aviso'):
            b.append(M._aviso('AVISO: deslocamento estimado do topo acima do limite (até 3 vezes) — rever D, s, '
                              'ficha ou apoio se o deslocamento importar para vizinhos e redes.'))
        b.append(M._kv([('δ (a) balanço' + (' (informativo)' if cc_des.get('deslocamento_metodo', 'viga_molas')
                                             == 'viga_molas' else '') + '; δ (b) Winkler',
                         f"{_mm((des.get('metodo_a') or {}).get('delta'))}; "
                                                        f"{_mm((des.get('metodo_b') or {}).get('delta'))}"),
                        ('δ adotado; limite; 3 × limite', f"{_mm(des.get('delta'))}; {_mm(des.get('limite'))}; "
                                                           f"{_mm(None if des.get('limite') is None else 3 * des['limite'])}"),
                        ('EI por estaca', '—' if des.get('EI') is None else nu(des['EI'], 'EI', 0))]))
    b += _verifs(cks)
    b += [M._aviso(a) for a in (des or {}).get('avisos', [])
          if 'AVISO' not in a and not a.startswith('Não atende (ELS')]
    return b, _estado_secao(cks)


# ---------------------------------------------------------------- 14. ruptura hidráulica


def _hidraulica(r) -> tuple[list, str | None]:
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
    g = r['geotecnia']
    cks = [k for k in g['checks'] if k.get('origem') == 'hidraulica']
    b = [M._eq([("Prisma de Terzaghi de largura D_f/2 no pé: FS = W'/U = i_c/i;   i = Δh/(L_c + L_e) "
                 '(perda de carga linear)', 'Terzaghi (1943); Das, cap. 9; Padfield & Mair')])]
    h = g.get('hidraulica')
    tirar = set(VC.LIMITACAO_HIDRAULICA for _ in [0])
    if h is not None and h.estado != NAO_APLICAVEL:
        b.append(M._kv([('Δh; i (gradiente médio)', f"{n(h.delta_h)} m; {n(h.i_saida, 3)}"),
                        ("i_c = γ'/γw", n(h.i_critico, 3)),
                        ("W'; U", f"{nt(h.W, 'forca_m', 1)}; {nu(h.U, 'forca_m', 1)}"),
                        ('FS; exigido', f"{n(h.FS)}; {n(h.FS_exigido)}")]))
        tirar |= set(h.hipoteses)
    b += _verifs(cks, tirar=tirar)
    b += [M._sub('Limitações do modelo'), M._aviso(VC.LIMITACAO_HIDRAULICA)]
    return b, _estado_secao(cks)


# ---------------------------------------------------------------- situações de projeto (fases)
# item 8.37c (P2 "Memória"; D-153): uma subseção por fase (apoios ativos, pressões, M, V, deslocada,
# reações) e o quadro-resumo com Md, Vd, a fase que governa e o estado. Só com `fases` no trecho.
TITULO_FASES = 'Situações de projeto — análise por fase'
SUBTITULO_QUADRO_FASES = 'Quadro-resumo das situações de projeto'
SUBTITULO_HIPOTESES_FASES = 'Hipóteses adotadas na análise por fase'
# item 8.37d (revisão do 8.37d): cada texto impresso uma vez; nas outras seções, a remissão
REMISSAO_NOTA_FASES = ('Situações de projeto: a fase dos números e diagramas mostrados e as fases que governam '
                       'Md, Vd e a ficha estão na nota da seção "Pressões de terra e água" e no quadro-resumo '
                       'da seção "' + TITULO_FASES + '".')
REMISSAO_HIPOTESES_FASES = ('Hipóteses da análise por fase (cadeia por etapas, apoios, sequência executiva) e '
                            'identificação da fase dos números mostrados: ver a seção "' + TITULO_FASES + '".')
_EMPUXO_TXT = {'ativo': 'ativo', 'repouso': 'em repouso (K0 = 1 − sen φ\')',
               'intermediario': 'intermediário ((Ka + K0)/2)'}
_COESAO_FASE = {'integral': 'integral', 'fracao': 'fração', 'zero': 'zero (desprezada)'}
_MODELO_TXT = {'equilibrio': 'equilíbrio-limite em balanço',
               'etapas': 'viga sobre molas com apoios — análise incremental por etapas',
               'independente': 'viga sobre molas com apoios — a partir do repouso (sem etapas)'}
_MODELO_CURTO = {'equilibrio': 'balanço (equilíbrio-limite)', 'etapas': 'apoios (por etapas)',
                 'independente': 'apoios (do repouso)'}


def _resultante(pts, z_ate):
    """∫ de 0 a z_ate de um diagrama em pontos [[z, v]] (ordenado; descontinuidade = z repetido)."""
    tot = 0.
    for (z1, v1), (z2, v2) in zip(pts, pts[1:]):
        if z1 >= z_ate:
            break
        if z2 > z_ate:
            v2 = v1 + (v2 - v1) * (z_ate - z1) / (z2 - z1) if z2 > z1 else v2
            z2 = z_ate
        tot += (v1 + v2) / 2. * (z2 - z1)
    return tot


def _txt_coesao(f):
    cr = f.get('criterio_coesao')
    if cr is None:
        return 'a dos Critérios'
    t = _COESAO_FASE.get(cr, cr)
    return t + (f' {n(f.get("fracao_coesao") or 0.)}·c\'' if cr == 'fracao' else '')


def _linhas_apoios(e):
    out = []
    for x in e.get('reacoes') or []:
        rig = 'rígida' if x.get('rigida') else f"K = {nu(x.get('rigidez') or 0., 'forca_m_m', 0)}"
        pc = '—' if not x.get('pre_carga') else nu(x['pre_carga'], 'forca_m', 1)
        inst = ('do repouso' if not x.get('y_inst') and not x.get('fase_inst') else
                f'fase "{x.get("fase_inst") or "—"}"; y_inst = {n((x.get("y_inst") or 0.) * 1e3, 1)} mm')
        val = lambda v, g, c=1: '—' if v is None else nt(v, g, c)
        out.append([x['tipo'], n(x['cota']), rig, pc, inst, val(x.get('Rk'), 'forca_estaca'), val(x.get('Rk_m'), 'forca_m'),
                    val(x.get('Rd'), 'forca_estaca')])
    return out


def _subsecao_fase(e, fx, k):
    f, an = fx['fase'], fx.get('analise')
    tipo = 'final' if e.get('final') else 'construção'
    modelo = e.get('modelo') or ('independente' if f.get('apoios') else 'equilibrio')
    b = [M._sub(f'Fase "{e["nome"]}" ({tipo}) — {e["estado"]}')]
    pares = [('Escavação (profundidade)', f'{n(e["cota_escavacao"])} m'),
             ('Empuxo do lado contido', _EMPUXO_TXT.get(e.get('tipo_empuxo'), e.get('tipo_empuxo'))),
             ("Coesão c' no ativo", _txt_coesao(f)),
             ('γf da fase', '—' if e.get('gamma_f') is None else n(e['gamma_f'])),
             ('Modelo', _MODELO_TXT.get(modelo, modelo)),
             ('Pé da estaca', '—' if e.get('z_pe') is None else f'z = {n(e["z_pe"])} m')]
    b.append(M._kv(pares))
    if an is None:
        b.append(M._aviso(e.get('mensagem') or 'Fase não calculada.'))
        return b
    rs = an['resumo']
    # apoios ativos e reações (P2 "Memória": desenho dos apoios → figura e quadro)
    if f.get('apoios'):
        b.append(M._par('Apoios ativos. Reações: Rk característica por estaca e por metro; Rd = γf·Rk '
                        'por estaca. Instalação: fase em que o apoio entrou e deslocamento da estaca no '
                        'ponto nesse momento — o apoio só reage ao deslocamento posterior.'))
        b.append(M._tab(['Apoio', 'z (m)', 'Rigidez', 'Pré-carga',
                         'Instalação (y_inst com as cargas características)', ru('Rk (kN/estaca)', 'forca_estaca'),
                         ru('Rk (kN/m)', 'forca_m'), ru('Rd (kN/estaca)', 'forca_estaca')], _linhas_apoios(e),
                        larguras=[.09, .07, .15, .1, .25, .11, .11, .12]))
    else:
        b.append(M._par('Apoios ativos: nenhum (cortina em balanço).'))
    dia = rs.get('diagramas') or {}
    dp, de = dia.get('pressoes'), dia.get('esforcos')
    pp = []
    if dp:
        zf = dp.get('z_fundo') or e['cota_escavacao']
        at = dp.get('ativo') or []
        if at:
            pp.append(('Empuxo do lado contido até o fundo de cálculo (por estaca)',
                       f"E = {nu(_resultante(at, zf), 'forca_estaca', 1)} (σ em z = 0: {nu(at[0][1], 'forca_m', 2)}; "
                       f"fundo de cálculo z = {n(zf)} m)"))
        liq = dp.get('liquida') or []
        if liq:
            pp.append(('Pressão aplicada à estaca (líquida), resultante até o pé',
                       nu(_resultante(liq, liq[-1][0]), 'forca_estaca', 1)))
    b.append(M._par('Pressões (' + ('viga com apoios: empuxo da fase acima do fundo e, abaixo, a '
                                    'diferença das pressões iniciais dos dois lados' if f.get('apoios') else
                                    'equilíbrio-limite adotado') + '):'))
    if pp:
        b.append(M._kv(pp))
    val = lambda v, g, c=1: '—' if v is None else nt(v, g, c)
    ep = [('Mk; Md', f"{val(e.get('Mk'), 'momento_estaca')}; {val(e.get('Md'), 'momento_estaca')} {_U.ut('momento_estaca')}"
           + ('' if rs.get('z_Mmax') is None else f" (z = {n(rs['z_Mmax'])} m)")),
          ('Vk; Vd', f"{val(e.get('Vk'), 'forca_estaca')}; {val(e.get('Vd'), 'forca_estaca')} {_U.ut('forca_estaca')}"
           + ('' if rs.get('z_Vmax') is None else f" (z = {n(rs['z_Vmax'])} m)"))]
    des = rs.get('deslocamento') or {}
    if des.get('delta') is not None:
        ep.append((des.get('rotulo') or 'Deslocamento do topo',
                   f"{_mm(des['delta'])} (limite {_mm(des.get('limite'))})"))
    b.append(M._kv(ep))
    et = e.get('etapas')
    if et and f.get('apoios'):
        b.append(M._par(f'Análise por etapas: parte da deformada e dos esforços da fase '
                        + (f'"{et["anterior"]}"' if et.get('anterior') else 'inicial (repouso)')
                        + f'; M, V e deslocamentos acumulados; acréscimo máximo de deslocamento nesta '
                        f'fase (combinação frequente) {_mm(et.get("dy_max"))}.'))
    elif et:
        b.append(M._par(f'Na cadeia por etapas (viga sobre molas sem apoios, informativa — só leva a '
                        f'deformada à fase seguinte): Mk = {nu(et["Mk"], "momento_estaca", 1)} em z = '
                        f'{n(et["z_Mmax"])} m; deslocamento máximo {_mm(et["delta"])} (combinação '
                        f'frequente). O ELU desta fase é o do equilíbrio-limite acima.'))
    fig = dict(resumo=dict(diagramas=dia, H=rs.get('H'), z0=rs.get('z0'), z_pe=rs.get('z_pe'),
                           apoios=[float(a['cota']) for a in f.get('apoios') or []]))
    b += [dict(tipo='figura_cortina_fase', fase=e['nome'], indice=k, figura=fig),
          M._par(f'Figura: fase "{e["nome"]}" — pressões por estaca, M e V característicos e deslocada'
                 + (' (marcas: apoios)' if f.get('apoios') else '') + '.')]
    return b


def _fases(r) -> tuple[list, str | None]:
    rs = r['resumo']
    ents, fxs = rs.get('fases') or [], r.get('fases') or []
    q = rs.get('quadro_fases') or {}
    b = []
    if q.get('etapas'):
        b.append(M._par('Análise incremental por etapas: as fases na ordem executiva; a fase k parte da '
                        'deformada e dos esforços da fase k − 1; o apoio que entra na fase k só reage ao '
                        'deslocamento posterior à sua instalação. Armadura pela envoltória dos esforços '
                        'acumulados de todas as fases.'))
    elif any(e.get('n_apoios') for e in ents):
        b.append(M._aviso('Fases com apoios analisadas a partir do repouso (sem análise por etapas)'
                          + (f": {q['motivo_etapas']}" if q.get('motivo_etapas') else '') + '.'))
    b.append(M._eq([('fase k: [K_viga + K_solo,k]·y_k = p_k − Σ apoios [P0 + K·(y_k − y_inst)];   laje rígida: '
                     'y = y_inst;   y_inst = y da fase anterior no ponto do apoio; tirante: y_inst = y depois da protensão, com T = P0 ao travar',
                     'Ou (2006), cap. 7; D-173'),
                    ('Md = γf·Mk da fase;   envoltória: Md = máx das fases, Vd = máx das fases',
                     'NBR 8681:2003; NBR 6118:2026, Tab. 11.1; MELHORIAS_CORTINAS P2.9')]))
    # revisão 1 do 8.37c: hipóteses da cadeia por etapas (e dos apoios bilaterais) impressas aqui
    if q.get('hipoteses'):
        b += [M._sub(SUBTITULO_HIPOTESES_FASES), M._lista(list(q['hipoteses']))]
    for k, (e, fx) in enumerate(zip(ents, fxs)):
        b += _subsecao_fase(e, fx, k)
    val = lambda v, c=1, g=None: '—' if v is None else (n(v, c) if g is None else nt(v, g, c))
    linhas = []
    for e, fx in zip(ents, fxs):
        des = ((fx.get('analise') or {}).get('resumo') or {}).get('deslocamento') or {}
        linhas.append([e['nome'], _MODELO_CURTO.get(e.get('modelo'), e.get('modelo') or '—'),
                       val(e.get('Md'), g='momento_estaca'), val(e.get('Vd'), g='forca_estaca'), val(e.get('z_pe'), 2),
                       '—' if des.get('delta') is None else n(des['delta'] * 1e3, 1), e['estado']])
    g = lambda kk: '—' if q.get(kk) is None else f'fase "{q[kk]}"'
    b += [M._sub(SUBTITULO_QUADRO_FASES),
          M._tab(['Fase', 'Modelo', ru('Md (kN·m/estaca)', 'momento_estaca'), ru('Vd (kN/estaca)', 'forca_estaca'), 'Pé z (m)', 'δ (mm)',
                  'Estado'], linhas, estado=6, larguras=[.16, .22, .13, .12, .1, .1, .17]),
          M._kv([('Md da envoltória', f"{val(q.get('Md'), g='momento_estaca')} {_U.ut('momento_estaca')} — {g('governa_M')}"),
                 ('Vd da envoltória', f"{val(q.get('Vd'), g='forca_estaca')} {_U.ut('forca_estaca')} — {g('governa_V')}"),
                 ('Ficha / pé', ('—' if q.get('z_pe') is None else f"z = {n(q['z_pe'])} m")
                  + f" — {g('governa_ficha')}"),
                 ('Análise das fases com apoios', 'incremental por etapas' if q.get('etapas') else
                  ('a partir do repouso (fallback)' if any(e.get('n_apoios') for e in ents) else
                   'não se aplica (sem apoios)')),
                 ('Estado das situações de projeto', q.get('estado') or '—')])]
    if q.get('aviso_fallback'):
        b.append(M._aviso(q['aviso_fallback']))
    b += [M._aviso(t) for t in q.get('notas_sequencia') or []]
    # item 8.47h: linhas de tirantes
    from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
    linhas_t = r.get('linhas_tirante') or []
    if linhas_t:
        forcas = lambda j: [TI.forca_tirante(linhas_t[j], x['Rk_m']) for e in ents for x in e.get('reacoes') or () if x.get('linha') == j + 1 and x.get('Rk_m') is not None]
        b += [M._sub('Linhas de tirantes'),
              M._tab(['Linha', 'z (m)', 'α (°)', 'Espaçamento (m)', 'Livre (m)', 'Bulbo (m)', ru('P0 (kN)', 'forca'), ru('T máx (kN)', 'forca'), 'Caráter'],
                     [[str(j + 1), n(l['z']), n(l['alpha'], 1), n(l['s_t']), n(l['L_l']), n(l['L_b']), nt(l['P0'], 'forca', 1), nt(max(forcas(j) + [float(l['P0'])]), 'forca', 1), 'provisório' if l['carater'] == 'provisoria' else 'permanente']
                      for j, l in enumerate(linhas_t)], larguras=[.08, .1, .08, .14, .1, .1, .1, .12, .18]),
              M._lista([f"{c['verificacao']}: {c['estado']}. {c['detalhe']}" for c in r['geotecnia']['checks'] + r['estrutura']['checks'] if c.get('origem') == 'tirantes'])]
    return b, q.get('estado')


# ---------------------------------------------------------------- 17. hipóteses e pendências


def _hipoteses(r, pc) -> list[str]:
    hip = list(r['geotecnia'].get('hipoteses') or []) + list(r['estrutura'].get('hipoteses') or [])
    h = r['geotecnia'].get('hidraulica')
    if h is not None and h.estado != NAO_APLICAVEL:
        hip += list(h.hipoteses)
    return M._dedup(hip)


def _rotulo(c):
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
    el = c.get('elemento')
    rot = VC.ROTULOS_ELEMENTO.get(el, el) if el else ''
    return (f"{rot[:1].upper()}{rot[1:]} · " if rot else '') + c['verificacao']


def _pendencias(r) -> list[str]:
    p = []
    for k, rot in (r['geotecnia'].get('erros') or {}).items():
        p.append(f'Etapa não calculada ({k}): {rot}')
    for c in r['geotecnia']['checks'] + r['estrutura']['checks']:
        if c['estado'] in (M.NAO_ATENDE, M.NAO_VERIFICADO):
            p.append(f"{_rotulo(c)} — {c['estado']}: {c['detalhe']}")
        elif c.get('aviso'):
            p.append(f"{_rotulo(c)} — Atende com aviso: {re.sub(r'^AVISO:\s*', '', c['detalhe'])}")
    ja = {c['detalhe'] for c in r['geotecnia']['checks'] + r['estrutura']['checks']}
    p += [a for a in list(r['geotecnia'].get('avisos') or []) + list(r['estrutura'].get('avisos') or [])
          if a not in ja]
    return M._dedup(p)


# ---------------------------------------------------------------- trecho


SUBTITULO_STATUS = 'Status do trecho'


def quadro_status(r) -> list:
    """Item 8.38 (MELHORIAS_CORTINAS P7.6; D-154): quadro no início da memória com o status separado
    — Geotecnia, Estrutura ELU, Estrutura ELS e Deslocamento — lido do resumo
    (`verificacao.status_cortina`), mais os avisos do P7.1/P7.2. Sem status no resumo: nada."""
    st_ = (r.get('resumo') or {}).get('status') or {}
    if not st_:
        return []
    linhas = [[g['rotulo'], g['estado'], str(g['n'])] for g in st_.values()]
    b = [M._sub(SUBTITULO_STATUS),
         M._tab(['Grupo', 'Estado', 'Verificações'], linhas, estado=1, larguras=[.45, .3, .25])]
    from estructo.fundacoes.cortinas.motor.cortina import verificacao as VC
    av = VC.avisos_p7([a for g in st_.values() for a in g.get('avisos') or []])
    return b + [M._aviso(a) for a in dict.fromkeys(av)]


def _texto_ec7(x):
    """Opção EC7 DA1-C2 (D-164): troca, em todo o texto da memória, a regra de Md e Vd."""
    if isinstance(x, str):
        if 'Ficha NÃO' in x or 'sem a verificação EC7' in x:           # fase com apoios: esforços da viga, sem C2
            return x
        x = x.replace('Md = γf·Mk da fase', 'Md da fase: máx(γf·Mk; M de C2) em balanço, γf·Mk com apoios')
        for a, b in (('Md = γf·Mk', 'Md = máx(γf·Mk; M de C2)'), ('Vd = γf·Vk', 'Vd = máx(γf·Vk; V de C2)'),
                     ('Mk = Md/γf', 'Mk = Md da opção C/γf'), ('Vk = Vd/γf', 'Vk = Vd da opção C/γf'),
                     ('Figura: pressões por estaca armada do equilíbrio adotado', 'Figura (EC7 DA1-C2: pressões e z0 com os parâmetros de cálculo quando eles '
                      'governam a ficha; M e V característicos, salvo sem empuxo líquido característico): pressões por estaca armada do equilíbrio adotado')):
            x = x.replace(a, b)
        return x.replace('sem novo γf', 'sem novo γf, ou M e V de C2, se maiores') if 'de C2, se maiores' not in x else x
    if isinstance(x, dict):
        return {k: _texto_ec7(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return type(x)(_texto_ec7(v) for v in x)
    return x


def memoria_trecho_cortina(project, i, r=None) -> dict:
    """Memória do trecho CORTINA i (mesmas chaves de `memoria.memoria_trecho`, mais `alertas` e
    `figura_cortina` — dados das figuras, só tipos simples). `r` = `analisar(project, i)`."""
    mem = _memoria_trecho_cortina(project, i, r)
    return _texto_ec7(mem) if project['segments'][i]['criteria']['cortina']['seguranca'] == P.SEGURANCA_EC7 else mem


def _memoria_trecho_cortina(project, i, r=None) -> dict:
    seg = project['segments'][i]
    r = analisar(project, i) if r is None else r
    L = P.comprimento_trecho(project, i)
    geo, est = r['geotecnia'], r['estrutura']
    s_fic, e_fic = _ficha(seg, r)
    s_sc, e_sc = _secao_circular(r)
    s_fis, e_fis = _secao_por_origem(r, ('fissuracao',), eqs=[
        # item 8.36 (P6; D-152) e 8.40b2 (D-160): M de serviço com passivo pleno e regra do domínio do wk pela σs
        ('M_ser = |M|máx do equilíbrio-limite com passivo pleno (Fp = 1), combinação frequente (ψ1·q)',
         'NBR 8681; NBR 6118:2026, 11.8.3.1; D-152'),
        ('σs > fyk: seção plastificada em serviço, sem wk (Não atende);   σs > 0,8·fyk: aviso',
         'NBR 6118:2026, 17.3.3.2; EN 1992-1-1, 7.2(5); D-152'),
        ('wk = mín[Ø·σs·3σs/(12,5η1·Es·fctm); Ø·σs·(4/ρr + 45)/(12,5η1·Es)] ≤ wk,lim (combinação frequente)',
         'NBR 6118:2026, 17.3.3.2; Tab. 13.4')])
    proc = ((est.get('elementos') or {}).get('estaca') or {}).get('processo') or {}
    s_pro, e_pro = _secao_por_origem(r, ('processo',), eqs=[
        ('fck,calc = mín(fck material; classe da Tab. 4);   γc,calc = máx(γc material; γc da Tab. 4)',
         'NBR 6122:2022, 8.6.3 e Tabela 4')], extra=proc.get('avisos') or [])
    ved = geo.get('vedacao') or {}
    s_ved, e_ved = _secao_por_origem_dupla(r, 'vedacao', extra=ved.get('avisos') or [])
    sec = geo.get('secante') or {}
    s_sec, e_sec = _secao_por_origem(r, ('secante',), grupo='geotecnia', eqs=[
        ('e = (D + Dp)/2 − s;   e_pé = e − 2·i·L (desvios opostos contados da plataforma)', 'geometria dos círculos')],
        extra=sec.get('avisos') or [])
    vg = (est.get('elementos') or {}).get('viga') or {}
    # item 8.38 (P7.5; D-154): com apoio na viga (cortina travada no topo) a viga recebe a reação
    eqs_vg = ([('Cortina travada no topo: q_d = |ΣRd| por metro dos apoios na viga (envoltória das fases); '
                'viga contínua de vãos iguais L = espaçamento das estacas armadas — equação dos três '
                'momentos: M_{i−1} + 4·M_i + M_{i+1} = −q·L²/2',
                'Clapeyron; Süssekind, Curso de Análise Estrutural, v. 2'),
               ('Flexão horizontal: seção girada bw = h, d_h = b − c − Øt − Ø/2; As da face = 2 barras de '
                'canto + pele;   cortante: VRd2, VRd3 com 2 ramos horizontais do estribo',
                'NBR 6118:2026, 17.2.2, 14.6.4.3, 17.4.2.2, 18.3.3.2'),
               ('Verificações construtivas: mínimos de viga, estribos, pele e ancoragem das barras da estaca',
                'NBR 6118:2026, 17.3.5.2, 17.4.1.1.1, 18.3, 9.4')]
              if vg.get('carga') else
              [('Sem carga calculada (balanço): mínimos de viga, estribos, pele e ancoragem das barras da estaca',
                'NBR 6118:2026, 17.3.5.2, 17.4.1.1.1, 18.3, 9.4')])
    va = r['resumo'].get('viga_alivio')
    if va and va.get('calculada') and not r['resumo'].get('viga_carga'):
        # item 8.94 (D-224): a carga da viga vem da mola da contribuição, não de um apoio sobre ela
        eqs_vg = [('Contribuição da viga: viga horizontal ' + va['vinculo'] + ' entre cantos, carga q_d = reação da mola por '
                   'metro; esforços e armadura no quadro abaixo', 'D-224'),
                  ('Flexão horizontal: seção girada bw = h, d_h = b − c − Øt − Ø/2; As da face = 2 barras de canto + pele;   '
                   'cortante: VRd2, VRd3 com 2 ramos horizontais do estribo', 'NBR 6118:2026, 17.2.2, 14.6.4.3, 17.4.2.2, 18.3.3.2')]
    s_vg, e_vg = _secao_por_origem(r, ('viga',), eqs=eqs_vg, extra=vg.get('avisos') or [])
    s_vg = s_vg + blocos_viga_alivio(va)
    s_des, e_des = _deslocamento(r)
    s_hid, e_hid = _hidraulica(r)
    s_esp, e_esp = _secao_por_origem(r, ('geometria',), grupo='geotecnia', eqs=[
        ('s real = L/nº de vãos ≤ s informado;   JUSTAPOSTA: s real ≥ D;   ESPACADA: s real > D;   '
         'SECANTE: 2·s real ≥ máx(D, Dp)', 'geometria em planta')])
    ext = list(geo.get('externas') or [])
    # item 8.37a (D-153): com fases, qual fase governa Md/Vd/ficha e de qual vêm os diagramas
    nota = [M._par(r['resumo']['nota_fases'])] if r['resumo'].get('nota_fases') else []
    # item 8.37d (revisão): a nota sai uma vez (pressões); os esforços remetem a ela
    remissao = [M._par(REMISSAO_NOTA_FASES)] if nota else []
    s_ext = M._blocos_externas(ext)
    secoes = [M._secao(TITULOS_CORTINA[0], quadro_status(r) + _dados(project, i, seg, L, r)),
              M._secao(TITULOS_CORTINA[1], _criterios(seg)),
              M._secao(TITULOS_CORTINA[2], nota + _pressoes(P.com_etapa_final(seg), r)),
              M._secao(TITULOS_CORTINA[3], s_fic, e_fic),
              M._secao(TITULOS_CORTINA[4], _larguras(seg, r)),
              M._secao(TITULOS_CORTINA[5], remissao + _esforcos(r)),
              M._secao(TITULOS_CORTINA[6], _conferencia(r)),
              M._secao(TITULOS_CORTINA[7], s_sc, e_sc),
              M._secao(TITULOS_CORTINA[8], s_fis, e_fis),
              M._secao(TITULOS_CORTINA[9], s_pro, e_pro),
              M._secao(TITULOS_CORTINA[10], s_ved, e_ved),
              M._secao(TITULOS_CORTINA[11], s_sec, e_sec),
              M._secao(TITULOS_CORTINA[12], s_vg, e_vg),
              M._secao(TITULO_DESLOCAMENTO_APOIOS if _com_apoios(r) else TITULOS_CORTINA[13], s_des,
                       e_des),
              M._secao(TITULOS_CORTINA[14], s_hid, e_hid),
              M._secao(TITULOS_CORTINA[15], s_esp, e_esp),
              M._secao(TITULOS_CORTINA[16], s_ext, M.VERIFICACAO_EXTERNA if ext else None)]
    # item 8.37c (P2 "Memória"; D-153): subseção por fase e quadro-resumo — só com fases no trecho
    if (seg.get('cortina') or {}).get('fases'):
        s_fs, e_fs = _fases(r)
        secoes.append(M._secao(TITULO_FASES, s_fs, e_fs))
    hip = _hipoteses(r, r.get('pressoes'))
    pend = _pendencias(r) + [f"{c['verificacao']}: {c['detalhe']}" for c in ext]
    refs: set[int] = set()
    _limpar_tudo(secoes, refs)
    for t in hip + pend:
        refs |= M.duvidas_citadas(t)
    hip = M._dedup([limpar(h) for h in hip])
    if (seg.get('cortina') or {}).get('fases'):
        # item 8.37d (revisão): as hipóteses da cadeia por etapas (impressas na seção das fases) e a
        # nota das fases (seção das pressões) saem uma vez só; aqui, a remissão
        q = r['resumo'].get('quadro_fases') or {}
        ja = {limpar(h) for h in q.get('hipoteses') or []} | {limpar(r['resumo'].get('nota_fases') or '')}
        hip = [h for h in hip if h not in ja] + [REMISSAO_HIPOTESES_FASES]
    pend = [limpar(x) for x in pend]
    obra = hipoteses_obra(refs, seg, com_apoios=_com_apoios(r), viga_carregada=bool(vg.get('carga')))
    secoes.append(M._secao(TITULOS_CORTINA[17], [
        M._sub('Hipóteses do cálculo'), M._lista(hip or ['—']),
        M._sub(SUBTITULO_HIPOTESES),
        # item 8.29 (D-138): os padrões da cortina deixaram de ser todos os mais severos — o texto
        # não pode chamar de "a favor da segurança" todo padrão
        M._par('Pontos que as normas não fixam ou valores ainda a conferir: "Hipótese conservadora '
               'adotada" marca a opção a favor da segurança; "Hipótese adotada" marca os padrões '
               'alinhados ao EC7/GEO5, as decisões e propostas aceitas pelo engenheiro e as escolhas '
               'feitas no trecho (ver o '
               'registro de hipóteses). O engenheiro responsável pode rever todas.'),
        M._lista(obra or ['Nenhuma hipótese adicional.']),
        M._sub('Pendências'),
        M._lista(pend or ['Nenhuma: todas as verificações aplicáveis atendem.']),
        M._sub('Referências normativas e bibliográficas'),
        dict(tipo='referencias', itens=list(M.REFERENCIAS[:4]) + list(REFERENCIAS_CORTINA))]))
    res = dict(r['resumo'])
    alertas = [re.sub(r'^AVISO:\s*', '', limpar(c['detalhe'])) for c in geo['checks'] + est['checks']
               if c.get('aviso')]
    estado = M.pior([e for e in (geo['estado'], est['estado']) if e] or [M.ATENDE])
    g = r['base'].get('geometria') or {}
    figura = dict(ficha=res.get('ficha'), comprimento=res.get('comprimento'), resumo=res,
                  geo=None if not g else dict(n=g['n'], s=g['s'], s_informado=g['s_informado']))
    return dict(nome=seg['name'], titulo=f"Trecho {seg['name']}", indice=i, L=L, tipologia='CORTINA',
                cortina=True, estado=estado, estado_estab=geo['estado'], estado_estrut=est['estado'],
                secoes=secoes, duvidas=sorted(refs), pendencias=pend, figura=None,
                figura_cortina=figura, alertas=alertas, hipoteses_obra=obra,
                analise_resumo={k: '—' for k in ('FS tombamento', 'FS deslizamento', 'Excentricidade e/B',
                                                 'Tensão na base σmáx', 'Capacidade de carga')},
                resumo_cortina=_resumo_linha(seg, res),
                externas=[dict(verificacao=c['verificacao'], estado=c['estado'],
                               detalhe=limpar(c['detalhe']), fonte=limpar(c['fonte'])) for c in ext])


def _secao_por_origem_dupla(r, origem, extra=()):
    """Vedação: o arqueamento é geotécnico e a laje é estrutural (mesma origem nas duas listas)."""
    cks = [k for k in r['geotecnia']['checks'] + r['estrutura']['checks'] if k.get('origem') == origem]
    b = [M._eq([('Sem vedação: vão livre s − D ≤ vão aceito em Critérios (arqueamento)', 'Bowles, cap. 13; CIRIA C580'),
                ('Concreto projetado: laje contínua entre estacas, p·l²/8 e 5pl/8 com a pressão ativa plena e a água; '
                 'As,mín, VRd1 e wk', 'NBR 6118:2026, 14.7, 17.3, 19.4')])]
    if len(cks) > 1:
        b.append(_tabela_checks(cks))
    b += _verifs(cks)
    b += [M._aviso(a) for a in extra]
    return b, _estado_secao(cks)


def _resumo_linha(seg, res) -> dict:
    """Números do quadro "Trechos de cortina" do resumo do projeto, já formatados."""
    a = res.get('armadura') or {}
    des = res.get('deslocamento') or {}
    from estructo.fundacoes.cortinas.motor.cortina import entradas as EN
    return dict(tipo=EN.NOMES_TIPO.get(seg['cortina']['tipo'], seg['cortina']['tipo']), D=n(seg['cortina']['D']), s=n(res.get('s'), 3),
                ficha='—' if res.get('ficha') is None else n(res['ficha']),
                Md='—' if res.get('Md') is None else nt(res['Md'], 'momento', 1),
                MRd='—' if a.get('MRd') is None else nt(a['MRd'], 'momento', 1),
                armadura='—' if not a else f"{a['n']} {M._bitola(a['diameter'])}",
                delta='—' if des.get('delta') is None else n(des['delta'] * 1e3, 1)
                + (' (aviso)' if des.get('aviso') else ''))
